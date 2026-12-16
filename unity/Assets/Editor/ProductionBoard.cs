using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.Networking;
using UnityEngine.UIElements;

// The server owns validation and SQLite transactions. No local mutable copy.
public class ProductionBoard : EditorWindow
{
    [Serializable] public class TaskRow { public string id, title, status; public string[] deps; }
    [Serializable] public class VersionRow { public int id, number, asset_id; public string asset_code, status, uri; }
    [Serializable] public class Snapshot { public TaskRow[] tasks; public VersionRow[] versions, current; public string[] ready, order; }
    [Serializable] public class Command
    {
        public int member_id=1, task_id, version_id, asset_id=1, episode_id=1, assignee_id=1;
        public int[] deps=new int[0];
        public string target, expected_status, decision, comment, uri, title;
    }
    private Snapshot model;
    private ScrollView list;
    private Label message;
    private TextField address;
    private int actor=1;
    private UnityWebRequest pending;
    private UnityWebRequestAsyncOperation request;
    private string endpoint="http://127.0.0.1:8765";
    [MenuItem("Animation/Production Board")]
    public static void Open() { GetWindow<ProductionBoard>("Production Board"); }
    public void CreateGUI()
    {
        rootVisualElement.Clear();
        rootVisualElement.Add(new Label("Производство эпизода") { style={fontSize=22, marginBottom=12} });
        address=new TextField("Адрес сервиса") { value=endpoint };
        rootVisualElement.Add(address);
        var roles=new DropdownField("Учебная роль",new List<string>{"Исполнитель","Режиссёр","Координатор"},0);
        roles.RegisterValueChangedCallback(e=>{actor=roles.index+1;DrawRows();});
        rootVisualElement.Add(roles);
        rootVisualElement.Add(new Button(()=>Send(null,null)){text="Обновить из SQLite"});
        message=new Label("Запустите python app/server.py, затем обновите данные.");
        message.style.whiteSpace=WhiteSpace.Normal;
        rootVisualElement.Add(message);
        list=new ScrollView(); list.style.flexGrow=1; rootVisualElement.Add(list);
        DrawRows();
    }
    private void Send(string operation, Command command)
    {
        if(pending!=null){message.text="Дождитесь ответа сервиса.";return;}
        endpoint=address.value.TrimEnd('/');
        if(!Uri.TryCreate(endpoint,UriKind.Absolute,out var url) || !url.IsLoopback){message.text="Используйте локальный адрес сервиса.";return;}
        pending=new UnityWebRequest(endpoint+"/api/"+(operation??"state"),operation==null?"GET":"POST");
        pending.downloadHandler=new DownloadHandlerBuffer();pending.timeout=10;
        if(command!=null){command.member_id=actor;pending.uploadHandler=new UploadHandlerRaw(Encoding.UTF8.GetBytes(JsonUtility.ToJson(command)));pending.SetRequestHeader("Content-Type","application/json");}
        request=pending.SendWebRequest();EditorApplication.update+=Poll;
    }
    private void Poll()
    {
        if(request==null || !request.isDone)return;
        EditorApplication.update-=Poll;
        try{
            if(pending.result!=UnityWebRequest.Result.Success){message.text="Операция отклонена: "+pending.downloadHandler.text+" "+pending.error;return;}
            var next=JsonUtility.FromJson<Snapshot>(pending.downloadHandler.text);
            if(next==null||next.tasks==null||next.versions==null)throw new InvalidOperationException("Некорректный ответ сервиса");
            model=next;DrawRows();message.text="Состояние получено из SQLite. Изменения сохранены сервисом.";
        }catch(Exception e){message.text=e.Message;}
        finally{pending.Dispose();pending=null;request=null;}
    }
    private void OnDisable(){EditorApplication.update-=Poll;pending?.Abort();pending?.Dispose();pending=null;request=null;}
    private static string[] Targets(string state)
    {
        switch(state){case "todo":case "rework":return new[]{"in_progress"};case "in_progress":return new[]{"review"};case "review":return new[]{"approved","rework"};default:return new string[0];}
    }
    private void DrawRows()
    {
        if(list==null)return;list.Clear();if(model==null)return;
        list.Add(new Label("Готовы к старту: "+string.Join(", ",model.ready)));
        foreach(var task in model.tasks){
            var t=task;var box=new VisualElement();box.style.marginTop=12;
            box.Add(new Label(t.id+" · "+t.title+" · "+t.status));
            box.Add(new Label("Зависимости: "+string.Join(", ",t.deps)));
            foreach(var target in Targets(t.status)){var next=target;box.Add(new Button(()=>Send("transition",new Command{task_id=int.Parse(t.id),target=next,expected_status=t.status})){text="Перевести в "+next});}
            foreach(var version in model.current){var v=version;box.Add(new Button(()=>Send("bind",new Command{task_id=int.Parse(t.id),version_id=v.id})){text="Закрепить "+v.asset_code+" v"+v.number});}
            list.Add(box);
        }
        list.Add(new Label("Версии материалов"));
        foreach(var version in model.versions){
            var v=version;var label=new Label(v.asset_code+" v"+v.number+" · "+v.status+" · "+v.uri);label.style.whiteSpace=WhiteSpace.Normal;list.Add(label);
            if(v.status=="review")foreach(var decision in new[]{"approved","rejected"}){var d=decision;list.Add(new Button(()=>Send("review",new Command{version_id=v.id,decision=d,comment="Решение в Production Board"})){text=d+" "+v.asset_code+" v"+v.number});}
        }
        var uri=new TextField("URI новой версии character");list.Add(uri);
        list.Add(new Button(()=>Send("version",new Command{asset_id=1,uri=uri.value})){text="Отправить новую версию на проверку"});
        var title=new TextField("Новая задача");list.Add(title);
        list.Add(new Button(()=>Send("task",new Command{title=title.value})){text="Координатор: добавить задачу"});
    }
}
