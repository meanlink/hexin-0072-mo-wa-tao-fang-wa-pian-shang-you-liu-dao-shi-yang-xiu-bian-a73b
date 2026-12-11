import hashlib
import struct

from sklearn.manifold import Isomap
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler

from domain.curve_shape import features

# 训练集（48 条合成参考）在进程内是不变的；同一条参考集只拟合一次流形，
# 之后每片试样只做一次 transform。十二片连续送评时避免反复重拟合。
_CACHE: dict[str, tuple[StandardScaler, Isomap, KNeighborsClassifier]] = {}
_CACHE_LIMIT = 4


def _signature(rows) -> str:
    digest = hashlib.sha256()
    for row in rows:
        digest.update(str(row["code"]).encode("utf-8"))
        digest.update(b"|")
        digest.update(str(row["outcome"]).encode("utf-8"))
        for value in row["near_points"]:
            digest.update(struct.pack("<d", float(value)))
        for value in row["far_points"]:
            digest.update(struct.pack("<d", float(value)))
        digest.update(b";")
    return digest.hexdigest()


def _train(rows):
    values = [features(row["near_points"], row["far_points"]) for row in rows]
    scale = StandardScaler()
    # 48 条参考样本很小，dense 求解器比 arpack 快且确定性更好（判定一致）。
    embedding = Isomap(n_neighbors=8, n_components=2, eigen_solver="dense", path_method="D")
    transformed = embedding.fit_transform(scale.fit_transform(values))
    estimate = KNeighborsClassifier(n_neighbors=3, weights="distance").fit(
        transformed, [row["outcome"] for row in rows],
    )
    return scale, embedding, estimate


def model_for(rows):
    key = _signature(rows)
    trained = _CACHE.get(key)
    if trained is None:
        trained = _train(rows)
        if len(_CACHE) >= _CACHE_LIMIT:
            _CACHE.clear()
        _CACHE[key] = trained
    return trained


def project(rows, near, far):
    """把一条近/远曲线投影到参考流形，返回 (shape, coords)。"""
    scale, embedding, estimate = model_for(rows)
    point = embedding.transform(scale.transform([features(near, far)]))
    coords = [float(component) for component in point[0]]
    return str(estimate.predict(point)[0]), coords


def fit(rows, near, far):
    return project(rows, near, far)
