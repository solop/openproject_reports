-- Привязка участников команды к проектам портфеля (роль × проект × человек).

CREATE TABLE nsi.project_team_assignment (
    team_id text NOT NULL,
    project_id bigint NOT NULL,
    role text NOT NULL,
    person_name text NOT NULL,
    person_id bigint,
    func_roles text[] DEFAULT '{}' NOT NULL,
    participation_type text,
    active boolean DEFAULT true NOT NULL,
    CONSTRAINT project_team_assignment_pkey PRIMARY KEY (team_id, project_id, role, person_name),
    CONSTRAINT project_team_assignment_role_check CHECK (
        role = ANY (ARRAY['developer'::text, 'technologist'::text, 'tester'::text])
    ),
    CONSTRAINT project_team_assignment_participation_check CHECK (
        participation_type IS NULL OR participation_type = ANY (ARRAY['primary'::text, 'involved'::text])
    )
);

ALTER TABLE ONLY nsi.project_team_assignment
    ADD CONSTRAINT project_team_assignment_team_id_fkey
    FOREIGN KEY (team_id) REFERENCES nsi.project_team(id) ON DELETE CASCADE;

ALTER TABLE ONLY nsi.project_team_assignment
    ADD CONSTRAINT project_team_assignment_project_id_fkey
    FOREIGN KEY (project_id) REFERENCES nsi.ref_project(id) ON DELETE CASCADE;

ALTER TABLE ONLY nsi.project_team_assignment
    ADD CONSTRAINT project_team_assignment_person_id_fkey
    FOREIGN KEY (person_id) REFERENCES nsi.ref_person(id) ON DELETE SET NULL;

CREATE INDEX idx_project_team_assignment_team ON nsi.project_team_assignment USING btree (team_id);
CREATE INDEX idx_project_team_assignment_project ON nsi.project_team_assignment USING btree (project_id);

COMMENT ON TABLE nsi.project_team_assignment IS 'Участник команды на проекте портфеля: роль, функц. роли разработчика, тип участия';
