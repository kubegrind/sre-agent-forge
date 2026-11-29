// Checks KQL with Microsoft's own parser against the columns that the queries rely on.
// Input: a JSON object of name to query on stdin. Nothing is executed.
using System.Text.Json;
using Kusto.Language;
using Kusto.Language.Symbols;

static TableSymbol Table(string name, string columns) => new(name, $"({columns})");

const string app = "TimeGenerated: datetime, Type: string, OperationId: string, Name: string, AppVersion: string, ";
var database = new DatabaseSymbol("workspace",
    Table("AppRequests", app + "Success: bool, ResultCode: string, DurationMs: real"),
    Table("AppDependencies", app + "Success: bool, Target: string, DependencyType: string, DurationMs: real"),
    Table("AppExceptions", app + "ExceptionType: string, ProblemId: string"),
    Table("AzureActivity", "TimeGenerated: datetime, OperationNameValue: string, ActivityStatusValue: string, ResourceGroup: string, _ResourceId: string"),
    Table("KubePodInventory", "TimeGenerated: datetime, Namespace: string, Name: string, PodStatus: string, PodRestartCount: int"),
    Table("ContainerLogV2", "TimeGenerated: datetime, PodNamespace: string, ContainerName: string, LogLevel: string"),
    Table("alertsmanagementresources", "name: string, type: string, properties: dynamic"));
var globals = GlobalState.Default.WithDatabase(database);

var queries = JsonSerializer.Deserialize<Dictionary<string, string>>(Console.In.ReadToEnd())!;
var failed = 0;
foreach (var (name, query) in queries)
{
    foreach (var problem in KustoCode.ParseAndAnalyze(query, globals).GetDiagnostics().Where(d => d.Severity == "Error"))
    {
        Console.WriteLine($"{name}: {problem.Message} at {problem.Start}");
        failed = 1;
    }
}
if (failed == 0) Console.WriteLine($"{queries.Count} KQL queries are valid.");
return failed;
