using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public class RoomDataManager : MonoBehaviour
{
    public static RoomDataManager Instance { get; private set; }

    public RoomData CurrentRoom { get; private set; } = new RoomData();
    private RoomObjectManager _roomObjectManager;
    private readonly Dictionary<string, RoomCustomPosition> _positions = new();
    private readonly HashSet<string> _renderedTypes = new();
    private List<RoomObject> _lastObjects = new();

    void Awake()
    {
        Instance = this;
    }

    IEnumerator Start()
    {
        // Visiting another user's room must never fall back to this user's data.
        if (RoomModeManager.CurrentMode == RoomMode.VisitRoom) yield break;
        while (RoomObjectManager.Instance == null || !RoomObjectManager.Instance.IsReadyForRoomListener)
            yield return null;

        _roomObjectManager = RoomObjectManager.Instance;
        _roomObjectManager.OnRoomObjectsChanged += ApplyRoomObjects;
        _roomObjectManager.OnInferredObjectsAdded += HandleInferredObjectsAdded;
        // Subscribe before starting: the initial snapshot restores existing objects too.
        _roomObjectManager.StartRoomListener();
        LoadCustomPositions();
    }

    void OnDestroy()
    {
        if (_roomObjectManager != null)
        {
            _roomObjectManager.OnRoomObjectsChanged -= ApplyRoomObjects;
            _roomObjectManager.OnInferredObjectsAdded -= HandleInferredObjectsAdded;
            _roomObjectManager.StopRoomListener();
        }
        if (Instance == this) Instance = null;
    }

    public void Load(RoomData data)
    {
        CurrentRoom = data ?? new RoomData();
    }

    public void FetchFromFirestore()
    {
        if (RoomObjectManager.Instance == null) return;
        RoomObjectManager.Instance.GetRoomObjects(
            objects =>
            {
                if (this == null) return;
                ApplyRoomObjects(objects);
                LoadCustomPositions();
            },
            err => Debug.LogWarning("[RoomDataManager] Firestore 로드 실패: " + err)
        );
    }

    private void LoadCustomPositions()
    {
        RoomObjectManager.Instance.GetCustomPositions(
            positions => { if (this != null) ApplyCustomPositions(positions); },
            err => Debug.LogWarning("[RoomDataManager] 커스텀 위치 로드 실패: " + err));
    }

    public void ApplyCustomPositions(List<RoomCustomPosition> positions)
    {
        _positions.Clear();
        if (positions != null)
            foreach (var position in positions)
                if (!string.IsNullOrEmpty(position.ObjectId)) _positions[position.ObjectId] = position;
        ApplyRoomObjects(_lastObjects);
    }

    // Skin loading can replace the desk after the initial Firestore snapshot.
    public void RefreshSurfacePlacements()
    {
        var spawner = GetComponent<OntologySpawnManager>();
        if (spawner == null) return;
        foreach (var obj in _lastObjects)
        {
            if (obj == null || (!string.IsNullOrEmpty(obj.ObjectId) && _positions.ContainsKey(obj.ObjectId))) continue;
            var item = Lookup(NormalizeName(obj.ObjectType));
            if (item != null && item.gameObject.activeInHierarchy)
                spawner.AlignWithTableSurface(item);
        }
    }

    // Reconcile the complete server snapshot, rather than only announcing new items.
    public void ApplyRoomObjects(List<RoomObject> objects)
    {
        _lastObjects = objects ?? new List<RoomObject>();
        RebuildItemIndex();
        var desired = new Dictionary<string, RoomObject>();
        var data = new RoomData();
        foreach (var obj in _lastObjects)
        {
            if (obj == null || string.IsNullOrEmpty(obj.ObjectType)) continue;
            desired[NormalizeName(obj.ObjectType)] = obj;
            data.furnitures.Add(ToFurnitureItemData(obj, _positions));
        }
        Load(data);

        foreach (var item in FindObjectsOfType<OntologyItem>(true))
        {
            if (item.gameObject.scene != gameObject.scene) continue;
            string key = NormalizeName(item.name);
            if (!desired.ContainsKey(key) || Lookup(key) != item) item.gameObject.SetActive(false);
        }
        _renderedTypes.RemoveWhere(key => !desired.ContainsKey(key));
        var spawner = GetComponent<OntologySpawnManager>();
        foreach (var pair in desired)
        {
            var item = Lookup(pair.Key);
            if (item == null || spawner == null)
            {
                Debug.LogWarning($"[RoomDataManager] 표시할 OntologyItem 또는 소환 매니저 없음: {pair.Key}");
                continue;
            }
            if (!_renderedTypes.Contains(pair.Key) || !item.gameObject.activeSelf)
                spawner.Spawn(item);
            var obj = pair.Value;
            if (!string.IsNullOrEmpty(obj.ObjectId) && _positions.TryGetValue(obj.ObjectId, out var position))
                item.transform.position = new Vector3(position.PositionX, position.PositionY, position.PositionZ);
            _renderedTypes.Add(pair.Key);
#if PAPER_EVALUATION
            Debug.Log($"[RoomVisual] type={obj.ObjectType} zone={obj.PlacementZone} active={item.gameObject.activeInHierarchy} renderers={item.GetComponentsInChildren<Renderer>().Length} position={item.transform.position}");
#endif
        }
    }

    // 온톨로지가 새 오브젝트를 추론·배치했을 때 토스트 알림 + 씬 배치
    private void HandleInferredObjectsAdded(List<RoomObject> inferred)
    {
        foreach (var obj in inferred)
        {
            Debug.Log($"[RoomDataManager] 추론 오브젝트 감지: {obj.ObjectType}");

            if (ToastController != null)
                ToastController.Show("방 업데이트", "생활 기록을 바탕으로 방에 새 소품을 추가했어요!", "myroom");
        }
    }

    // objectType → this room scene's OntologyItem registry, including inactive templates.
    private Dictionary<string, OntologyItem> _itemIndex;

    private OntologyItem Lookup(string normalizedKey)
    {
        if (_itemIndex != null && _itemIndex.TryGetValue(normalizedKey, out var it) && it != null)
            return it;   // it == null : 씬 전환으로 파괴된 참조 → 미스 처리해 재구축 유도
        return null;
    }

    // 씬의 모든 OntologyItem을 정규화 이름으로 인덱싱. 접미사 없는 정확 이름을 우선 채택.
    private void RebuildItemIndex()
    {
        _itemIndex = new Dictionary<string, OntologyItem>();
        foreach (var item in FindObjectsOfType<OntologyItem>(true))
        {
            if (item.gameObject.scene != gameObject.scene) continue;
            string key = NormalizeName(item.gameObject.name);
            bool exact = item.gameObject.name.Trim().ToLowerInvariant() == key; // "coffee_cup (1)" 배제
            if (!_itemIndex.TryGetValue(key, out var existing) || existing == null || exact)
                _itemIndex[key] = item;
        }
    }

    // 매칭용 이름 정규화: Unity 복제 접미사 제거 + trim + 소문자.
    private static string NormalizeName(string s)
    {
        if (string.IsNullOrEmpty(s)) return "";
        int p = s.IndexOf(" (");
        if (p > 0 && s.EndsWith(")")) s = s.Substring(0, p);
        return s.Trim().ToLowerInvariant();
    }

    private ToastController _toastController;
    private ToastController ToastController
    {
        get
        {
            if (_toastController == null)
                _toastController = FindObjectOfType<ToastController>();
            return _toastController;
        }
    }

    public void Save()
    {
        if (RoomObjectManager.Instance == null) return;
        var objects = new List<RoomObject>();
        foreach (var f in CurrentRoom.furnitures)
        {
            objects.Add(new RoomObject
            {
                ObjectId            = f.furnitureType,
                ObjectType          = f.furnitureType,
                PositionX           = f.position.x,
                PositionY           = f.position.y,
                PositionZ           = f.position.z,
                InferredFrom        = f.inferredFrom,
                InferredFromConcept = f.inferredFromConcept,
            });
        }
        RoomObjectManager.Instance.SaveCustomLayout(objects);
    }

    private static FurnitureItemData ToFurnitureItemData(RoomObject obj, Dictionary<string, RoomCustomPosition> positionMap)
    {
        Vector3 position = Vector3.zero;
        if (positionMap != null && !string.IsNullOrEmpty(obj.ObjectId)
            && positionMap.TryGetValue(obj.ObjectId, out var p))
            position = new Vector3(p.PositionX, p.PositionY, p.PositionZ);

        return new FurnitureItemData
        {
            furnitureType       = obj.ObjectType,
            designIndex         = 0,
            position            = position,
            rotation            = Vector3.zero,
            inferredFrom        = obj.InferredFrom,
            inferredFromConcept = obj.InferredFromConcept,
        };
    }
}
