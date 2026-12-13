// Compiled with the production Unity model sources; no Editor or Firebase connection.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

public static class ClientContractCheck
{
    private static Dictionary<string, object> Map(JObject row)
    {
        return row.Properties().ToDictionary(p => p.Name, p =>
            p.Value.Type == JTokenType.Integer ? (object)p.Value.Value<long>() :
            p.Value.Type == JTokenType.Float ? (object)p.Value.Value<double>() :
            p.Value.Type == JTokenType.Boolean ? (object)p.Value.Value<bool>() :
            p.Value.Type == JTokenType.Null ? null : (object)p.Value.Value<string>());
    }

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    private static string Hash(string path)
    {
        using (var hash = SHA256.Create())
        using (var file = File.OpenRead(path))
            return BitConverter.ToString(hash.ComputeHash(file)).Replace("-", "").ToLowerInvariant();
    }

    public static int Main(string[] args)
    {
        if (args.Length != 3) throw new ArgumentException("runs.json output.json repository-root");
        if (File.Exists(args[1])) throw new IOException("Output already exists");
        JObject data;
        // Firestore payload dates here are strings. Do not let the JSON loader
        // silently reinterpret ISO strings as DateTime values.
        using (var input = File.OpenText(args[0]))
        using (var reader = new JsonTextReader(input) { DateParseHandling = DateParseHandling.None })
            data = JObject.Load(reader);
        var failures = new List<string>();
        int stages = 0, quests = 0, objects = 0, expectedChecks = 0;
        foreach (var run in data["runs"])
        {
            int stageNumber = 0;
            foreach (var stage in run["stages"])
            {
                stageNumber++;
                stages++;
                var label = run["id"] + "/" + run["repetition"] + "/" + stageNumber;
                try
                {
                    var docs = (JObject)stage["saved_documents"];
                    var questMaps = docs.Properties().Where(p => p.Name.StartsWith("quests/"))
                        .SelectMany(p => p.Value["quests"]).Cast<JObject>().ToList();
                    var models = questMaps.Select((q, i) => Quest.FromMap(Map(q), i)).ToList();
                    quests += models.Count;
                    for (int i = 0; i < models.Count; i++)
                    {
                        Require(models[i].Index == i, "quest index changed");
                        var roundTrip = models[i].ToMap();
                        foreach (var property in questMaps[i].Properties())
                        {
                            Require(roundTrip.ContainsKey(property.Name), "quest field lost: " + property.Name);
                            Require(JToken.DeepEquals(JToken.FromObject(roundTrip[property.Name]), property.Value),
                                "quest round-trip mismatch: " + property.Name);
                        }
                    }
                    var objectMaps = docs.Properties().Where(p => p.Name.StartsWith("room_objects/"))
                        .SelectMany(p => p.Value["objects"]).Cast<JObject>().ToList();
                    var room = objectMaps.Select(q => RoomObject.FromMap(Map(q))).ToList();
                    objects += room.Count;
                    for (int i = 0; i < room.Count; i++)
                    {
                        var roundTrip = room[i].ToMap();
                        foreach (var property in objectMaps[i].Properties())
                        {
                            Require(roundTrip.ContainsKey(property.Name), "room field lost: " + property.Name);
                            Require(JToken.DeepEquals(JToken.FromObject(roundTrip[property.Name]), property.Value),
                                "room round-trip mismatch: " + property.Name);
                        }
                    }
                    foreach (var check in stage["checks"])
                    {
                        var path = check["path"] as JArray;
                        if (path == null || (string)path[0] != "documents") continue;
                        JToken actual;
                        string key = (string)path[2];
                        switch ((string)path[1])
                        {
                            case "quests":
                                actual = JArray.FromObject(models.Where(q => q.Title == key)
                                    .Select(q => q.IsCompleted).OrderBy(v => v));
                                break;
                            case "objects":
                                actual = new JValue(room.Count(q => q.ObjectType == key));
                                break;
                            case "zones":
                                actual = JArray.FromObject(room.Where(q => q.ObjectType == key)
                                    .Select(q => q.PlacementZone).Distinct().OrderBy(v => v));
                                break;
                            default: continue; // Persona is outside these two production models.
                        }
                        expectedChecks++;
                        Require(JToken.DeepEquals(actual, check["expected"]), "model expectation failed: " + check["label"]);
                    }
                }
                catch (Exception ex) { failures.Add(label + ": " + ex.Message); }
            }
        }
        Require(stages > 0 && expectedChecks > 0 && quests > 0 && objects > 0, "Empty evidence set");
        var paths = new[] {
            "Unity/Assets/02_Scripts/Firebase/CRUD/Quest.cs",
            "Unity/Assets/02_Scripts/Firebase/CRUD/RoomObject.cs",
            "Functions/evaluation/ClientContractCheck.cs",
            "Functions/evaluation/check_client_contract.ps1"
        };
        File.WriteAllText(args[1], JsonConvert.SerializeObject(new {
            passed = failures.Count == 0, stages, quests, objects, expectedChecks, failures,
            input = Path.GetFullPath(args[0]), inputSha256 = Hash(args[0]),
            sourceSha256 = paths.ToDictionary(p => p, p => Hash(Path.Combine(args[2], p))),
            scope = "Production C# Quest/RoomObject parsing and round-trip only; no Unity UI, SDK network, SQLite or device"
        }, Formatting.Indented));
        Console.WriteLine($"Stages={stages}, quests={quests}, room objects={objects}, expectations={expectedChecks}, failures={failures.Count}");
        return failures.Count == 0 ? 0 : 1;
    }
}
