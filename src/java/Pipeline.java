import java.nio.file.*;
import java.io.IOException;
import java.util.*;

public class Pipeline {
    enum Status { todo, in_progress, review, approved, rework }
    enum VersionStatus { review, approved, rejected }
    static abstract class WorkItem {
        final String id;
        final String title;
        WorkItem(String id, String title) {
            this.id = Objects.requireNonNull(id);
            this.title = Objects.requireNonNull(title);
        }
        abstract String kind();
    }
    static final class ProductionTask extends WorkItem {
        private Status status;
        final List<String> dependencies;
        ProductionTask(String id, String title, Status status, List<String> deps) {
            super(id, title);
            this.status = status;
            this.dependencies = List.copyOf(deps);
        }
        Status status() { return status; }
        @Override String kind() { return "production_task"; }
    }
    record AssetVersion(String assetId, int number, VersionStatus status, String uri) {}
    interface TaskRepository {
        List<ProductionTask> load() throws IOException;
    }
    static final class CsvTaskRepository implements TaskRepository {
        private final Path path;
        CsvTaskRepository(Path path) { this.path = path; }
        public List<ProductionTask> load() throws IOException {
            List<ProductionTask> result = new ArrayList<>();
            List<String> rows = Files.readAllLines(path);
            for (int i = 1; i < rows.size(); i++) {
                String[] c = rows.get(i).split(",", -1);
                if (c.length != 4) throw new IllegalArgumentException("four fields required");
                List<String> deps = c[3].isEmpty() ? List.of() : Arrays.asList(c[3].split("\\|", -1));
                result.add(new ProductionTask(c[0], c[1], Status.valueOf(c[2]), deps));
            }
            return result;
        }
    }
    interface Planner { List<String> order(List<ProductionTask> tasks); }
    static final class KahnPlanner implements Planner {
        public List<String> order(List<ProductionTask> tasks) {
            Map<String, ProductionTask> index = index(tasks);
            Map<String, Integer> degree = new LinkedHashMap<>();
            Map<String, List<String>> outgoing = new HashMap<>();
            for (ProductionTask t : tasks) {
                degree.put(t.id, t.dependencies.size());
                outgoing.put(t.id, new ArrayList<>());
            }
            for (ProductionTask t : tasks)
                for (String d : t.dependencies) outgoing.get(d).add(t.id);
            Deque<String> queue = new ArrayDeque<>();
            for (String id : index.keySet()) if (degree.get(id) == 0) queue.addLast(id);
            List<String> order = new ArrayList<>();
            while (!queue.isEmpty()) {
                String id = queue.removeFirst();
                order.add(id);
                for (String next : outgoing.get(id)) {
                    int n = degree.get(next) - 1;
                    degree.put(next, n);
                    if (n == 0) queue.addLast(next);
                }
            }
            if (order.size() != tasks.size()) throw new IllegalArgumentException("dependency cycle");
            return order;
        }
    }
    static Map<String, ProductionTask> index(List<ProductionTask> tasks) {
        Map<String, ProductionTask> index = new LinkedHashMap<>();
        for (ProductionTask t : tasks) {
            if (t.id.isEmpty() || index.putIfAbsent(t.id, t) != null)
                throw new IllegalArgumentException("duplicate or empty task ID");
            if (new HashSet<>(t.dependencies).size() != t.dependencies.size())
                throw new IllegalArgumentException("duplicate dependency");
        }
        for (ProductionTask t : tasks) for (String d : t.dependencies)
            if (!index.containsKey(d)) throw new IllegalArgumentException("unknown dependency");
        return index;
    }
    static final class PipelineService {
        private final Planner planner;
        PipelineService(Planner planner) { this.planner = planner; }
        List<String> ready(List<ProductionTask> tasks) {
            Map<String, ProductionTask> index = index(tasks);
            planner.order(tasks);
            List<String> ready = new ArrayList<>();
            for (ProductionTask t : tasks)
                if ((t.status() == Status.todo || t.status() == Status.rework)
                    && t.dependencies.stream().allMatch(d -> index.get(d).status() == Status.approved))
                    ready.add(t.id);
            return ready;
        }
        void transition(List<ProductionTask> tasks, String id, Status target, String role) {
            Map<String, ProductionTask> index = index(tasks);
            planner.order(tasks);
            ProductionTask t = Objects.requireNonNull(index.get(id));
            boolean allowed = switch (t.status()) {
                case todo, rework -> target == Status.in_progress;
                case in_progress -> target == Status.review;
                case review -> target == Status.approved || target == Status.rework;
                case approved -> false;
            };
            if (!allowed) throw new IllegalArgumentException("invalid status transition");
            boolean reviewing = target == Status.approved || target == Status.rework;
            if (!(reviewing ? "reviewer" : "artist").equals(role))
                throw new SecurityException("role required");
            if (target == Status.in_progress && t.dependencies.stream().anyMatch(
                    d -> index.get(d).status() != Status.approved))
                throw new IllegalArgumentException("dependencies are not approved");
            t.status = target;
        }
        Optional<AssetVersion> current(List<AssetVersion> versions, String assetId) {
            Set<String> seen = new HashSet<>();
            AssetVersion best = null;
            for (AssetVersion v : versions) {
                if (v.number() < 1 || !seen.add(v.assetId() + ":" + v.number()))
                    throw new IllegalArgumentException("duplicate or nonpositive version");
                if (v.assetId().equals(assetId) && v.status() == VersionStatus.approved
                    && (best == null || v.number() > best.number())) best = v;
            }
            return Optional.ofNullable(best);
        }
    }
    static List<AssetVersion> versions(Path path) throws IOException {
        List<AssetVersion> result = new ArrayList<>();
        List<String> lines = Files.readAllLines(path);
        for (int i = 1; i < lines.size(); i++) {
            String[] c = lines.get(i).split(",", -1);
            result.add(new AssetVersion(c[0], Integer.parseInt(c[1]), VersionStatus.valueOf(c[2]), c[3]));
        }
        return result;
    }
    public static void main(String[] args) throws Exception {
        Path data = Path.of(args.length == 0 ? "data" : args[0]);
        List<ProductionTask> tasks = new CsvTaskRepository(data.resolve("tasks.csv")).load();
        Planner planner = new KahnPlanner();
        PipelineService service = new PipelineService(planner);
        System.out.println("order=" + String.join("|", planner.order(tasks)));
        System.out.println("ready=" + String.join("|", service.ready(tasks)));
        System.out.println("current=" + service.current(versions(data.resolve("versions.csv")),
                           "character").map(v -> String.valueOf(v.number())).orElse("none"));
    }
}
