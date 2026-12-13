using System;
using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace OntologyMetaverse.Tests.Editor
{
    public class RoomVisualizationTests
    {
        private Scene _scene;
        private RoomDataManager _manager;
        private string _scenePath;

        [SetUp]
        public void SetUp()
        {
            _scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            _scenePath = "Assets/Tests/Editor/RoomVisualTemporary_" + Guid.NewGuid().ToString("N") + ".unity";
            Assert.That(EditorSceneManager.SaveScene(_scene, _scenePath), Is.True);
            var root = new GameObject("RoomManagers");
            SceneManager.MoveGameObjectToScene(root, _scene);
            root.AddComponent<OntologySpawnManager>();
            _manager = root.AddComponent<RoomDataManager>();
        }

        [TearDown]
        public void TearDown()
        {
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            if (!string.IsNullOrEmpty(_scenePath)) AssetDatabase.DeleteAsset(_scenePath);
        }

        private OntologyItem Item(string name, Scene? scene = null)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            SceneManager.MoveGameObjectToScene(go, scene ?? _scene);
            var item = go.AddComponent<OntologyItem>();
            item.zone = OntologyItem.OntologyZone.Ignore;
            go.SetActive(false);
            return item;
        }

        private static RoomObject Object(string type, string id = null) => new RoomObject
        {
            ObjectId = id ?? type,
            ObjectType = type,
            PlacementZone = type == "coffee_cup" ? "desk" : "wall",
            InferredFrom = "paper_fixture",
        };

        [Test]
        public void InitialSnapshot_RestoresBothObjectsWithoutNewItemNotification()
        {
            var cup = Item("coffee_cup");
            var frame = Item("photo_frame_friends");
            var other = Item("dumbbell");
            _manager.ApplyRoomObjects(new List<RoomObject> { Object("coffee_cup"), Object("photo_frame_friends") });
            Assert.That(cup.gameObject.activeInHierarchy, Is.True);
            Assert.That(frame.gameObject.activeInHierarchy, Is.True);
            Assert.That(other.gameObject.activeSelf, Is.False);
            Assert.That(_manager.CurrentRoom.furnitures.Count, Is.EqualTo(2));
        }

        [Test]
        public void RepeatedSnapshot_PreservesPositionAndDoesNotDuplicateItems()
        {
            var cup = Item("coffee_cup");
            var objects = new List<RoomObject> { Object("coffee_cup") };
            _manager.ApplyRoomObjects(objects);
            cup.transform.position = new Vector3(10, 20, 30);
            _manager.ApplyRoomObjects(objects);
            Assert.That(cup.transform.position, Is.EqualTo(new Vector3(10, 20, 30)));
            Assert.That(_scene.GetRootGameObjects().SelectMany(go => go.GetComponentsInChildren<OntologyItem>(true)).Count(), Is.EqualTo(1));
        }

        [Test]
        public void RemovedObjects_AreHiddenAndCanBeRestored()
        {
            var cup = Item("coffee_cup");
            _manager.ApplyRoomObjects(new List<RoomObject> { Object("coffee_cup") });
            _manager.ApplyRoomObjects(new List<RoomObject>());
            Assert.That(cup.gameObject.activeSelf, Is.False);
            Assert.That(_manager.CurrentRoom.furnitures, Is.Empty);
            _manager.ApplyRoomObjects(new List<RoomObject> { Object("coffee_cup") });
            Assert.That(cup.gameObject.activeInHierarchy, Is.True);
        }

        [Test]
        public void CustomPositionArrivingAfterSnapshot_UsesStableObjectId()
        {
            var cup = Item("coffee_cup");
            _manager.ApplyRoomObjects(new List<RoomObject> { Object("coffee_cup", "PlaceHabit:cafe_coffee_cup") });
            _manager.ApplyCustomPositions(new List<RoomCustomPosition>
            {
                new RoomCustomPosition { ObjectId = "PlaceHabit:cafe_coffee_cup", PositionX = 3, PositionY = 4, PositionZ = 5 }
            });
            Assert.That(cup.transform.position, Is.EqualTo(new Vector3(3, 4, 5)));
            Assert.That(_manager.CurrentRoom.furnitures[0].position, Is.EqualTo(new Vector3(3, 4, 5)));
        }

        [Test]
        public void Matching_PrefersExactNameAndDoesNotEnableDuplicateTemplate()
        {
            var clone = Item("coffee_cup (1)");
            var exact = Item("coffee_cup");
            _manager.ApplyRoomObjects(new List<RoomObject> { Object("COFFEE_CUP") });
            Assert.That(exact.gameObject.activeSelf, Is.True);
            Assert.That(clone.gameObject.activeSelf, Is.False);
        }

        [Test]
        public void Snapshot_DoesNotChangeObjectsInAnotherLoadedScene()
        {
            var otherScene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
            try
            {
                var other = Item("coffee_cup", otherScene);
                var own = Item("coffee_cup");
                _manager.ApplyRoomObjects(new List<RoomObject> { Object("coffee_cup") });
                Assert.That(own.gameObject.activeSelf, Is.True);
                Assert.That(other.gameObject.activeSelf, Is.False);
            }
            finally { EditorSceneManager.CloseScene(otherScene, true); }
        }

        private static Bounds BoundsOf(GameObject target, Transform exclude = null)
        {
            var renderers = target.GetComponentsInChildren<Renderer>(true)
                .Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy
                    && (exclude == null || !renderer.transform.IsChildOf(exclude))).ToArray();
            Assert.That(renderers, Is.Not.Empty);
            var bounds = renderers[0].bounds;
            foreach (var renderer in renderers.Skip(1)) bounds.Encapsulate(renderer.bounds);
            return bounds;
        }

        [Test]
        public void TablePlacement_AlignsMeshBottomWithSurfaceDespiteOffsetPivot()
        {
            var desk = GameObject.CreatePrimitive(PrimitiveType.Cube);
            desk.transform.position = new Vector3(10, 4, 20);
            desk.transform.localScale = new Vector3(12, 2, 8);
            var editor = new GameObject("FurnitureEditor").AddComponent<FurnitureEditController>();
            editor.deskObject = desk;
            var hiddenModel = GameObject.CreatePrimitive(PrimitiveType.Cube);
            hiddenModel.transform.SetParent(desk.transform, false);
            hiddenModel.transform.localPosition = new Vector3(0, 50, 0);
            hiddenModel.GetComponent<Renderer>().enabled = false;
            var cup = new GameObject("coffee_cup");
            cup.transform.position = new Vector3(50, 40, 60);
            var mesh = GameObject.CreatePrimitive(PrimitiveType.Cube);
            mesh.transform.SetParent(cup.transform, false);
            mesh.transform.localPosition = new Vector3(2, 3, -1);
            mesh.transform.localScale = new Vector3(2, 4, 2);
            var item = cup.AddComponent<OntologyItem>();
            item.zone = OntologyItem.OntologyZone.TableSurface;
            cup.SetActive(false);
            _manager.GetComponent<OntologySpawnManager>().Spawn(item);
            var support = BoundsOf(desk);
            var actual = BoundsOf(cup);
            Assert.That(actual.min.y, Is.EqualTo(support.max.y).Within(0.02f));
            Assert.That(actual.min.x, Is.GreaterThanOrEqualTo(support.min.x - 0.02f));
            Assert.That(actual.max.x, Is.LessThanOrEqualTo(support.max.x + 0.02f));
            Assert.That(actual.min.z, Is.GreaterThanOrEqualTo(support.min.z - 0.02f));
            Assert.That(actual.max.z, Is.LessThanOrEqualTo(support.max.z + 0.02f));
        }

        [Test]
        public void ActualRoomScene_HasConnectedRendererAndRenderableCupAndFrame()
        {
            var scene = EditorSceneManager.OpenScene("Assets/01_Scenes/3DRoomScene.unity", OpenSceneMode.Additive);
            try
            {
                var managers = scene.GetRootGameObjects().SelectMany(go => go.GetComponentsInChildren<RoomDataManager>(true)).ToArray();
                Assert.That(managers.Length, Is.EqualTo(1));
                Assert.That(managers[0].GetComponent<OntologySpawnManager>(), Is.Not.Null);
                typeof(RoomDataManager).GetMethod("Awake", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).Invoke(managers[0], null);
                managers[0].ApplyRoomObjects(new List<RoomObject> { Object("coffee_cup"), Object("photo_frame_friends") });
                // Match runtime ordering: the async skin load can complete later.
                var customizer = scene.GetRootGameObjects().SelectMany(go => go.GetComponentsInChildren<RoomFurnitureCustomizer>(true)).Single();
                customizer.ApplyAll();
                var items = scene.GetRootGameObjects().SelectMany(go => go.GetComponentsInChildren<OntologyItem>(true)).ToArray();
                foreach (var type in new[] { "coffee_cup", "photo_frame_friends" })
                {
                    var item = items.Single(candidate => candidate.name == type);
                    Assert.That(item.gameObject.activeInHierarchy, Is.True, type);
                    var renderers = item.GetComponentsInChildren<Renderer>();
                    Assert.That(renderers.Length, Is.GreaterThan(0), type);
                    Assert.That(renderers.Any(renderer => renderer.enabled && renderer.bounds.size.sqrMagnitude > 0), Is.True, type);
                }
                var editor = scene.GetRootGameObjects().SelectMany(go => go.GetComponentsInChildren<FurnitureEditController>(true)).Single();
                var desk = editor.deskObject;
                var entry = customizer.entries.Single(value => value.target == desk);
                var bodyPaths = new[] { "kitchenIsland/kitchenIsland_body", "desk/desk_body", "bedsideTable" };
                Assert.That(entry.placementSurfacePaths, Is.EqualTo(bodyPaths));
                for (int variant = 0; variant < bodyPaths.Length; variant++)
                {
                    entry.modelIndex = variant;
                    customizer.ApplyEntry(entry);
                    var bodyRoot = desk.transform.Find("__ModelOverride") ?? desk.transform;
                    var body = bodyRoot.Find(bodyPaths[variant]).GetComponent<Renderer>();
                    Assert.That(body.enabled && body.gameObject.activeInHierarchy, Is.True);
                    var cupBounds = BoundsOf(items.Single(item => item.name == "coffee_cup").gameObject);
                    var deskBounds = body.bounds;
                    Assert.That(cupBounds.min.y, Is.EqualTo(deskBounds.max.y).Within(0.02f), $"Cup must rest on actual desk body for variant {variant}");
                    Assert.That(cupBounds.min.x, Is.GreaterThanOrEqualTo(deskBounds.min.x - 0.02f));
                    Assert.That(cupBounds.max.x, Is.LessThanOrEqualTo(deskBounds.max.x + 0.02f));
                    Assert.That(cupBounds.min.z, Is.GreaterThanOrEqualTo(deskBounds.min.z - 0.02f));
                    Assert.That(cupBounds.max.z, Is.LessThanOrEqualTo(deskBounds.max.z + 0.02f));
                }
                managers[0].ApplyCustomPositions(new List<RoomCustomPosition>
                {
                    new RoomCustomPosition { ObjectId = "coffee_cup", PositionX = 3, PositionY = 4, PositionZ = 5 }
                });
                customizer.ApplyAll();
                Assert.That(items.Single(item => item.name == "coffee_cup").transform.position, Is.EqualTo(new Vector3(3, 4, 5)), "Skin refresh must preserve the user's saved position");
            }
            finally { EditorSceneManager.CloseScene(scene, true); }
        }
    }
}
