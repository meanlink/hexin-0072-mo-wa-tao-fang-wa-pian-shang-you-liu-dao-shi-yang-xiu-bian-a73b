from sklearn.manifold import Isomap
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler

from domain.curve_shape import features


def fit(rows,near,far):
    values=[features(row["near_points"],row["far_points"]) for row in rows]
    scale=StandardScaler()
    embedding=Isomap(n_neighbors=8,n_components=2,eigen_solver="arpack",path_method="D")
    transformed=embedding.fit_transform(scale.fit_transform(values))
    estimate=KNeighborsClassifier(n_neighbors=3,weights="distance").fit(
        transformed,[row["outcome"] for row in rows],
    )
    point=embedding.transform(scale.transform([features(near,far)]))
    coords=[float(component) for component in point[0]]
    return str(estimate.predict(point)[0]),coords
