CREATE TABLE luma_tasks (
    task_id bigint PRIMARY KEY,
    title text NOT NULL,
    rank integer NOT NULL CHECK (rank BETWEEN 1 AND 5)
);
