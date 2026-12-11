CREATE TABLE flow_examples(
    code text PRIMARY KEY,
    near_points double precision[] NOT NULL CHECK(cardinality(near_points)=6),
    far_points double precision[] NOT NULL CHECK(cardinality(far_points)=6),
    outcome text NOT NULL CHECK(outcome IN ('joined','stepped'))
);
