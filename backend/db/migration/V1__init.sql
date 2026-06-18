-- Единая начальная схема БД (source, nsi, report).
-- Собрано из миграций V1..V18; seed-данные NSI — в R__nsi_seed.sql.

CREATE SCHEMA IF NOT EXISTS nsi;


--
-- Name: report; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA IF NOT EXISTS report;


--
-- Name: source; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA IF NOT EXISTS source;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: _seed_excluded_project_name; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi._seed_excluded_project_name (
    project_name text NOT NULL,
    reason text DEFAULT 'no_tech_check'::text NOT NULL
);


--
-- Name: custom_field_def; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.custom_field_def (
    field_key text NOT NULL,
    source_kind text NOT NULL,
    label text NOT NULL,
    report_role text NOT NULL,
    value_kind text NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: excluded_project; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.excluded_project (
    project_id bigint NOT NULL,
    reason text DEFAULT 'no_tech_check'::text NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: manager_status_column; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.manager_status_column (
    column_id text NOT NULL,
    label text NOT NULL,
    short_label text NOT NULL,
    source_kind text NOT NULL,
    status_name text,
    sort_order smallint NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: project_team; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.project_team (
    id text NOT NULL,
    name text NOT NULL,
    team_lead_name text,
    team_lead_login text,
    active boolean DEFAULT true NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: project_team_member; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.project_team_member (
    team_id text NOT NULL,
    role text NOT NULL,
    person_name text NOT NULL,
    person_id bigint,
    active boolean DEFAULT true NOT NULL
);


--
-- Name: project_team_project; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.project_team_project (
    team_id text NOT NULL,
    project_id bigint NOT NULL,
    active boolean DEFAULT true NOT NULL
);


--
-- Name: ref_person; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.ref_person (
    id bigint NOT NULL,
    full_name text NOT NULL,
    login text,
    first_seen timestamp with time zone DEFAULT now() NOT NULL,
    last_seen timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: ref_priority; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.ref_priority (
    name text NOT NULL,
    first_seen timestamp with time zone DEFAULT now() NOT NULL,
    last_seen timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: ref_project; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.ref_project (
    id bigint NOT NULL,
    identifier text,
    name text NOT NULL,
    active boolean,
    first_seen timestamp with time zone DEFAULT now() NOT NULL,
    last_seen timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: ref_status; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.ref_status (
    name text NOT NULL,
    first_seen timestamp with time zone DEFAULT now() NOT NULL,
    last_seen timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: ref_wp_type; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.ref_wp_type (
    name text NOT NULL,
    first_seen timestamp with time zone DEFAULT now() NOT NULL,
    last_seen timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: report_param; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.report_param (
    key text NOT NULL,
    value_text text,
    value_int integer,
    value_ts timestamp with time zone,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: role; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.role (
    code text NOT NULL,
    label text NOT NULL,
    sort_order smallint DEFAULT 0 NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: status_set; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.status_set (
    code text NOT NULL,
    description text,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: status_set_member; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.status_set_member (
    set_code text NOT NULL,
    status_name text NOT NULL
);


--
-- Name: wp_type_rule; Type: TABLE; Schema: nsi; Owner: -
--

CREATE TABLE nsi.wp_type_rule (
    type_name text NOT NULL,
    in_report boolean DEFAULT false NOT NULL,
    in_structure boolean DEFAULT false NOT NULL,
    parent_optional boolean DEFAULT false NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: activity_line; Type: TABLE; Schema: report; Owner: -
--

CREATE TABLE report.activity_line (
    activity_id bigint NOT NULL,
    ord smallint NOT NULL,
    field_name text DEFAULT 'тАФ'::text NOT NULL,
    from_value text DEFAULT 'тАФ'::text NOT NULL,
    to_value text DEFAULT 'тАФ'::text NOT NULL
);


--
-- Name: TABLE activity_line; Type: COMMENT; Schema: report; Owner: -
--

COMMENT ON TABLE report.activity_line IS '╨б╤В╤А╨╛╨║╨╕ ╨╕╨╖╨╝╨╡╨╜╨╡╨╜╨╕╨╣ ╨▓ ╨╖╨░╨┐╨╕╤Б╨╕ ╨╢╤Г╤А╨╜╨░╨╗╨░ (field/from/to)';


--
-- Name: attachment; Type: TABLE; Schema: report; Owner: -
--

CREATE TABLE report.attachment (
    work_package_id bigint NOT NULL,
    ord smallint NOT NULL,
    filename text NOT NULL
);


--
-- Name: TABLE attachment; Type: COMMENT; Schema: report; Owner: -
--

COMMENT ON TABLE report.attachment IS '╨в╨╡╨║╤Г╤Й╨╕╨╡ ╨▓╨╗╨╛╨╢╨╡╨╜╨╕╤П ╨╖╨░╨┤╨░╤З╨╕ (replay ╨╢╤Г╤А╨╜╨░╨╗╨░); ╨╖╨░╨┐╨╛╨╗╨╜╤П╨╡╤В╤Б╤П etl.load_source.build_report';


--
-- Name: status_event; Type: TABLE; Schema: report; Owner: -
--

CREATE TABLE report.status_event (
    activity_id bigint NOT NULL,
    work_package_id bigint NOT NULL,
    changed_at timestamp with time zone NOT NULL,
    user_id bigint,
    user_name text,
    from_status text,
    to_status text NOT NULL,
    change_type text DEFAULT 'status'::text NOT NULL,
    comment text,
    built_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: TABLE status_event; Type: COMMENT; Schema: report; Owner: -
--

COMMENT ON TABLE report.status_event IS '╨б╨╝╨╡╨╜╤Л ╤Б╤В╨░╤В╤Г╤Б╨░ ╨┐╨╛ ╨╖╨░╨┤╨░╤З╨░╨╝; ╨╖╨░╨┐╨╛╨╗╨╜╤П╨╡╤В╤Б╤П etl.load_source.build_report (activity_parser.py)';


--
-- Name: task; Type: TABLE; Schema: report; Owner: -
--

CREATE TABLE report.task (
    work_package_id bigint NOT NULL,
    project_id bigint NOT NULL,
    project_name text NOT NULL,
    subject text NOT NULL,
    type_name text DEFAULT 'тАФ'::text NOT NULL,
    status_name text DEFAULT 'тАФ'::text NOT NULL,
    priority_name text DEFAULT 'тАФ'::text NOT NULL,
    author_name text DEFAULT 'тАФ'::text NOT NULL,
    assignee_name text DEFAULT 'тАФ'::text NOT NULL,
    developer_name text DEFAULT 'тАФ'::text NOT NULL,
    technologist_name text DEFAULT 'тАФ'::text NOT NULL,
    tester_name text DEFAULT 'тАФ'::text NOT NULL,
    project_team text DEFAULT 'тАФ'::text NOT NULL,
    parent_id bigint,
    parent_subject text DEFAULT 'тАФ'::text NOT NULL,
    progress smallint DEFAULT 0 NOT NULL,
    estimated_hours numeric(12,2),
    spent_hours numeric(12,2),
    created_at timestamp with time zone,
    updated_at timestamp with time zone,
    created_display text DEFAULT 'тАФ'::text NOT NULL,
    updated_display text DEFAULT 'тАФ'::text NOT NULL,
    description text DEFAULT ''::text NOT NULL,
    built_at timestamp with time zone DEFAULT now() NOT NULL,
    start_date date,
    due_date date
);


--
-- Name: TABLE task; Type: COMMENT; Schema: report; Owner: -
--

COMMENT ON TABLE report.task IS '╨Ч╨░╨┤╨░╤З╨╕ ╨▓ ╤Д╨╛╤А╨╝╨░╤В╨╡ API ╨╛╤В╤З╤С╤В╨░; ╨╖╨░╨┐╨╛╨╗╨╜╤П╨╡╤В╤Б╤П etl.load_source.build_report';


--
-- Name: COLUMN task.start_date; Type: COMMENT; Schema: report; Owner: -
--

COMMENT ON COLUMN report.task.start_date IS '╨Я╨╗╨░╨╜╨╛╨▓╨░╤П ╨┤╨░╤В╨░ ╨╜╨░╤З╨░╨╗╨░ (OpenProject startDate)';


--
-- Name: COLUMN task.due_date; Type: COMMENT; Schema: report; Owner: -
--

COMMENT ON COLUMN report.task.due_date IS '╨Я╨╗╨░╨╜╨╛╨▓╨░╤П ╨┤╨░╤В╨░ ╨╛╨║╨╛╨╜╤З╨░╨╜╨╕╤П (OpenProject dueDate)';


--
-- Name: task_activity; Type: TABLE; Schema: report; Owner: -
--

CREATE TABLE report.task_activity (
    activity_id bigint NOT NULL,
    work_package_id bigint NOT NULL,
    changed_at timestamp with time zone NOT NULL,
    changed_at_display text DEFAULT 'тАФ'::text NOT NULL,
    user_name text DEFAULT 'тАФ'::text NOT NULL,
    comment text DEFAULT ''::text NOT NULL,
    built_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: TABLE task_activity; Type: COMMENT; Schema: report; Owner: -
--

COMMENT ON TABLE report.task_activity IS '╨Ц╤Г╤А╨╜╨░╨╗ OpenProject ╨┐╨╛ ╨╖╨░╨┤╨░╤З╨░╨╝; ╨╖╨░╨┐╨╛╨╗╨╜╤П╨╡╤В╤Б╤П etl.load_source.build_report';


--
-- Name: v_task_last_status; Type: VIEW; Schema: report; Owner: -
--

CREATE VIEW report.v_task_last_status AS
 SELECT DISTINCT ON (work_package_id) work_package_id,
    changed_at AS last_changed_at,
    to_status AS last_status
   FROM report.status_event e
  ORDER BY work_package_id, changed_at DESC, activity_id DESC;


--
-- Name: VIEW v_task_last_status; Type: COMMENT; Schema: report; Owner: -
--

COMMENT ON VIEW report.v_task_last_status IS '╨Я╨╛╤Б╨╗╨╡╨┤╨╜╨╡╨╡ ╤Б╨╛╨▒╤Л╤В╨╕╨╡ ╤Б╨╝╨╡╨╜╤Л ╤Б╤В╨░╤В╤Г╤Б╨░ ╨┐╨╛ ╨╖╨░╨┤╨░╤З╨╡ (╨┤╨╗╤П stale-╨╝╨╡╤В╤А╨╕╨║ ╨╕ ╤Д╨╕╨╗╤М╤В╤А╨╛╨▓)';


--
-- Name: activity; Type: TABLE; Schema: source; Owner: -
--

CREATE TABLE source.activity (
    id bigint NOT NULL,
    work_package_id bigint NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone,
    version integer,
    user_name text,
    user_href text,
    user_id bigint,
    comment_raw text,
    payload jsonb
);


--
-- Name: activity_detail; Type: TABLE; Schema: source; Owner: -
--

CREATE TABLE source.activity_detail (
    activity_id bigint NOT NULL,
    ord smallint NOT NULL,
    html text,
    raw_text text
);


--

CREATE TABLE source.load_log (
    id bigint NOT NULL,
    exported_at timestamp with time zone,
    load_years integer,
    load_period_from timestamp with time zone,
    filter_by text,
    load_mode text,
    zip_path text,
    loaded_at timestamp with time zone DEFAULT now() NOT NULL,
    meta jsonb DEFAULT '{}'::jsonb NOT NULL
);


--
-- Name: load_log_id_seq; Type: SEQUENCE; Schema: source; Owner: -
--

CREATE SEQUENCE source.load_log_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: load_log_id_seq; Type: SEQUENCE OWNED BY; Schema: source; Owner: -
--

ALTER SEQUENCE source.load_log_id_seq OWNED BY source.load_log.id;


--
-- Name: membership; Type: TABLE; Schema: source; Owner: -
--

CREATE TABLE source.membership (
    id bigint NOT NULL,
    project_id bigint NOT NULL,
    principal_name text,
    principal_href text,
    principal_id bigint,
    created_at timestamp with time zone,
    payload jsonb NOT NULL
);


--
-- Name: project; Type: TABLE; Schema: source; Owner: -
--

CREATE TABLE source.project (
    id bigint NOT NULL,
    identifier text,
    name text NOT NULL,
    active boolean,
    loaded_at timestamp with time zone,
    payload jsonb NOT NULL
);


--
-- Name: relation; Type: TABLE; Schema: source; Owner: -
--

CREATE TABLE source.relation (
    id bigint NOT NULL,
    relation_type text,
    reverse_type text,
    name text,
    description text,
    from_work_package_id bigint NOT NULL,
    to_work_package_id bigint NOT NULL,
    payload jsonb NOT NULL
);


--
-- Name: work_package; Type: TABLE; Schema: source; Owner: -
--

CREATE TABLE source.work_package (
    id bigint NOT NULL,
    project_id bigint NOT NULL,
    parent_id bigint,
    subject text NOT NULL,
    description_raw text,
    description_format text,
    percentage_done smallint,
    estimated_time text,
    spent_time text,
    remaining_time text,
    start_date date,
    due_date date,
    derived_start_date date,
    derived_due_date date,
    created_at timestamp with time zone,
    updated_at timestamp with time zone,
    lock_version integer,
    custom_fields jsonb DEFAULT '{}'::jsonb NOT NULL,
    payload jsonb NOT NULL,
    loaded_at timestamp with time zone
);


--
-- Name: work_package_link; Type: TABLE; Schema: source; Owner: -
--

CREATE TABLE source.work_package_link (
    work_package_id bigint NOT NULL,
    link_name text NOT NULL,
    ord smallint DEFAULT 0 NOT NULL,
    href text,
    title text,
    resource_type text,
    resource_id bigint
);


--
-- Name: load_log id; Type: DEFAULT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.load_log ALTER COLUMN id SET DEFAULT nextval('source.load_log_id_seq'::regclass);


--
-- Name: _seed_excluded_project_name _seed_excluded_project_name_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi._seed_excluded_project_name
    ADD CONSTRAINT _seed_excluded_project_name_pkey PRIMARY KEY (project_name);


--
-- Name: custom_field_def custom_field_def_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.custom_field_def
    ADD CONSTRAINT custom_field_def_pkey PRIMARY KEY (field_key);


--
-- Name: excluded_project excluded_project_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.excluded_project
    ADD CONSTRAINT excluded_project_pkey PRIMARY KEY (project_id);


--
-- Name: manager_status_column manager_status_column_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.manager_status_column
    ADD CONSTRAINT manager_status_column_pkey PRIMARY KEY (column_id);


--
-- Name: project_team_member project_team_member_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.project_team_member
    ADD CONSTRAINT project_team_member_pkey PRIMARY KEY (team_id, role, person_name);


--
-- Name: project_team project_team_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.project_team
    ADD CONSTRAINT project_team_pkey PRIMARY KEY (id);


--
-- Name: project_team_project project_team_project_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.project_team_project
    ADD CONSTRAINT project_team_project_pkey PRIMARY KEY (team_id, project_id);


--
-- Name: ref_person ref_person_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.ref_person
    ADD CONSTRAINT ref_person_pkey PRIMARY KEY (id);


--
-- Name: ref_priority ref_priority_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.ref_priority
    ADD CONSTRAINT ref_priority_pkey PRIMARY KEY (name);


--
-- Name: ref_project ref_project_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.ref_project
    ADD CONSTRAINT ref_project_pkey PRIMARY KEY (id);


--
-- Name: ref_status ref_status_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.ref_status
    ADD CONSTRAINT ref_status_pkey PRIMARY KEY (name);


--
-- Name: ref_wp_type ref_wp_type_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.ref_wp_type
    ADD CONSTRAINT ref_wp_type_pkey PRIMARY KEY (name);


--
-- Name: report_param report_param_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.report_param
    ADD CONSTRAINT report_param_pkey PRIMARY KEY (key);


--
-- Name: role role_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.role
    ADD CONSTRAINT role_pkey PRIMARY KEY (code);


--
-- Name: status_set_member status_set_member_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.status_set_member
    ADD CONSTRAINT status_set_member_pkey PRIMARY KEY (set_code, status_name);


--
-- Name: status_set status_set_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.status_set
    ADD CONSTRAINT status_set_pkey PRIMARY KEY (code);


--
-- Name: wp_type_rule wp_type_rule_pkey; Type: CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.wp_type_rule
    ADD CONSTRAINT wp_type_rule_pkey PRIMARY KEY (type_name);


--
-- Name: activity_line activity_line_pkey; Type: CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.activity_line
    ADD CONSTRAINT activity_line_pkey PRIMARY KEY (activity_id, ord);


--
-- Name: attachment attachment_pkey; Type: CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.attachment
    ADD CONSTRAINT attachment_pkey PRIMARY KEY (work_package_id, ord);


--
-- Name: status_event status_event_pkey; Type: CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.status_event
    ADD CONSTRAINT status_event_pkey PRIMARY KEY (activity_id);


--
-- Name: task_activity task_activity_pkey; Type: CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.task_activity
    ADD CONSTRAINT task_activity_pkey PRIMARY KEY (activity_id);


--
-- Name: task task_pkey; Type: CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.task
    ADD CONSTRAINT task_pkey PRIMARY KEY (work_package_id);


--
-- Name: activity_detail activity_detail_pkey; Type: CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.activity_detail
    ADD CONSTRAINT activity_detail_pkey PRIMARY KEY (activity_id, ord);


--
-- Name: activity activity_pkey; Type: CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.activity
    ADD CONSTRAINT activity_pkey PRIMARY KEY (id);


--

ALTER TABLE ONLY source.load_log
    ADD CONSTRAINT load_log_pkey PRIMARY KEY (id);


--
-- Name: membership membership_pkey; Type: CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.membership
    ADD CONSTRAINT membership_pkey PRIMARY KEY (id);


--
-- Name: project project_pkey; Type: CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.project
    ADD CONSTRAINT project_pkey PRIMARY KEY (id);


--
-- Name: relation relation_pkey; Type: CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.relation
    ADD CONSTRAINT relation_pkey PRIMARY KEY (id);


--
-- Name: work_package_link work_package_link_pkey; Type: CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.work_package_link
    ADD CONSTRAINT work_package_link_pkey PRIMARY KEY (work_package_id, link_name, ord);


--
-- Name: work_package work_package_pkey; Type: CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.work_package
    ADD CONSTRAINT work_package_pkey PRIMARY KEY (id);


--
-- Name: idx_project_team_project_pid; Type: INDEX; Schema: nsi; Owner: -
--

CREATE INDEX idx_project_team_project_pid ON nsi.project_team_project USING btree (project_id);


--
-- Name: idx_ref_person_name; Type: INDEX; Schema: nsi; Owner: -
--

CREATE INDEX idx_ref_person_name ON nsi.ref_person USING btree (full_name);


--
-- Name: idx_ref_project_name; Type: INDEX; Schema: nsi; Owner: -
--

CREATE INDEX idx_ref_project_name ON nsi.ref_project USING btree (name);


--
-- Name: idx_status_set_member_name; Type: INDEX; Schema: nsi; Owner: -
--

CREATE INDEX idx_status_set_member_name ON nsi.status_set_member USING btree (status_name);


--
-- Name: idx_report_task_created; Type: INDEX; Schema: report; Owner: -
--

CREATE INDEX idx_report_task_created ON report.task USING btree (created_at);


--
-- Name: idx_report_task_parent; Type: INDEX; Schema: report; Owner: -
--

CREATE INDEX idx_report_task_parent ON report.task USING btree (parent_id);


--
-- Name: idx_report_task_project; Type: INDEX; Schema: report; Owner: -
--

CREATE INDEX idx_report_task_project ON report.task USING btree (project_id);


--
-- Name: idx_report_task_status; Type: INDEX; Schema: report; Owner: -
--

CREATE INDEX idx_report_task_status ON report.task USING btree (status_name);


--
-- Name: idx_report_task_type; Type: INDEX; Schema: report; Owner: -
--

CREATE INDEX idx_report_task_type ON report.task USING btree (type_name);


--
-- Name: idx_status_event_changed; Type: INDEX; Schema: report; Owner: -
--

CREATE INDEX idx_status_event_changed ON report.status_event USING btree (changed_at);


--
-- Name: idx_status_event_wp_changed; Type: INDEX; Schema: report; Owner: -
--

CREATE INDEX idx_status_event_wp_changed ON report.status_event USING btree (work_package_id, changed_at);


--
-- Name: idx_task_activity_wp_changed; Type: INDEX; Schema: report; Owner: -
--

CREATE INDEX idx_task_activity_wp_changed ON report.task_activity USING btree (work_package_id, changed_at, activity_id);


--

CREATE INDEX idx_activity_created ON source.activity USING btree (created_at);


--
-- Name: idx_activity_wp; Type: INDEX; Schema: source; Owner: -
--

CREATE INDEX idx_activity_wp ON source.activity USING btree (work_package_id);


--
-- Name: idx_membership_project; Type: INDEX; Schema: source; Owner: -
--

CREATE INDEX idx_membership_project ON source.membership USING btree (project_id);


--
-- Name: idx_relation_from; Type: INDEX; Schema: source; Owner: -
--

CREATE INDEX idx_relation_from ON source.relation USING btree (from_work_package_id);


--
-- Name: idx_relation_to; Type: INDEX; Schema: source; Owner: -
--

CREATE INDEX idx_relation_to ON source.relation USING btree (to_work_package_id);


--
-- Name: idx_wp_link_name; Type: INDEX; Schema: source; Owner: -
--

CREATE INDEX idx_wp_link_name ON source.work_package_link USING btree (link_name);


--
-- Name: idx_wp_parent; Type: INDEX; Schema: source; Owner: -
--

CREATE INDEX idx_wp_parent ON source.work_package USING btree (parent_id);


--
-- Name: idx_wp_project; Type: INDEX; Schema: source; Owner: -
--

CREATE INDEX idx_wp_project ON source.work_package USING btree (project_id);


--
-- Name: excluded_project excluded_project_project_id_fkey; Type: FK CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.excluded_project
    ADD CONSTRAINT excluded_project_project_id_fkey FOREIGN KEY (project_id) REFERENCES nsi.ref_project(id) ON DELETE CASCADE;


--
-- Name: project_team_member project_team_member_person_id_fkey; Type: FK CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.project_team_member
    ADD CONSTRAINT project_team_member_person_id_fkey FOREIGN KEY (person_id) REFERENCES nsi.ref_person(id) ON DELETE SET NULL;


--
-- Name: project_team_member project_team_member_team_id_fkey; Type: FK CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.project_team_member
    ADD CONSTRAINT project_team_member_team_id_fkey FOREIGN KEY (team_id) REFERENCES nsi.project_team(id) ON DELETE CASCADE;


--
-- Name: project_team_project project_team_project_project_id_fkey; Type: FK CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.project_team_project
    ADD CONSTRAINT project_team_project_project_id_fkey FOREIGN KEY (project_id) REFERENCES nsi.ref_project(id) ON DELETE CASCADE;


--
-- Name: project_team_project project_team_project_team_id_fkey; Type: FK CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.project_team_project
    ADD CONSTRAINT project_team_project_team_id_fkey FOREIGN KEY (team_id) REFERENCES nsi.project_team(id) ON DELETE CASCADE;


--
-- Name: status_set_member status_set_member_set_code_fkey; Type: FK CONSTRAINT; Schema: nsi; Owner: -
--

ALTER TABLE ONLY nsi.status_set_member
    ADD CONSTRAINT status_set_member_set_code_fkey FOREIGN KEY (set_code) REFERENCES nsi.status_set(code) ON DELETE CASCADE;


--
-- Name: activity_line activity_line_activity_id_fkey; Type: FK CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.activity_line
    ADD CONSTRAINT activity_line_activity_id_fkey FOREIGN KEY (activity_id) REFERENCES report.task_activity(activity_id) ON DELETE CASCADE;


--
-- Name: attachment attachment_work_package_id_fkey; Type: FK CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.attachment
    ADD CONSTRAINT attachment_work_package_id_fkey FOREIGN KEY (work_package_id) REFERENCES source.work_package(id) ON DELETE CASCADE;


--
-- Name: status_event status_event_work_package_id_fkey; Type: FK CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.status_event
    ADD CONSTRAINT status_event_work_package_id_fkey FOREIGN KEY (work_package_id) REFERENCES source.work_package(id) ON DELETE CASCADE;


--
-- Name: task_activity task_activity_activity_id_fkey; Type: FK CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.task_activity
    ADD CONSTRAINT task_activity_activity_id_fkey FOREIGN KEY (activity_id) REFERENCES source.activity(id) ON DELETE CASCADE;


--
-- Name: task_activity task_activity_work_package_id_fkey; Type: FK CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.task_activity
    ADD CONSTRAINT task_activity_work_package_id_fkey FOREIGN KEY (work_package_id) REFERENCES source.work_package(id) ON DELETE CASCADE;


--
-- Name: task task_parent_id_fkey; Type: FK CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.task
    ADD CONSTRAINT task_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES source.work_package(id) ON DELETE SET NULL;


--
-- Name: task task_project_id_fkey; Type: FK CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.task
    ADD CONSTRAINT task_project_id_fkey FOREIGN KEY (project_id) REFERENCES source.project(id);


--
-- Name: task task_work_package_id_fkey; Type: FK CONSTRAINT; Schema: report; Owner: -
--

ALTER TABLE ONLY report.task
    ADD CONSTRAINT task_work_package_id_fkey FOREIGN KEY (work_package_id) REFERENCES source.work_package(id) ON DELETE CASCADE;


--
-- Name: activity_detail activity_detail_activity_id_fkey; Type: FK CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.activity_detail
    ADD CONSTRAINT activity_detail_activity_id_fkey FOREIGN KEY (activity_id) REFERENCES source.activity(id) ON DELETE CASCADE;


--
-- Name: activity activity_work_package_id_fkey; Type: FK CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.activity
    ADD CONSTRAINT activity_work_package_id_fkey FOREIGN KEY (work_package_id) REFERENCES source.work_package(id) ON DELETE CASCADE;


--
-- Name: work_package fk_work_package_parent; Type: FK CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.work_package
    ADD CONSTRAINT fk_work_package_parent FOREIGN KEY (parent_id) REFERENCES source.work_package(id) ON DELETE SET NULL DEFERRABLE INITIALLY DEFERRED;


--
-- Name: membership membership_project_id_fkey; Type: FK CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.membership
    ADD CONSTRAINT membership_project_id_fkey FOREIGN KEY (project_id) REFERENCES source.project(id) ON DELETE CASCADE;


--
-- Name: relation relation_from_work_package_id_fkey; Type: FK CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.relation
    ADD CONSTRAINT relation_from_work_package_id_fkey FOREIGN KEY (from_work_package_id) REFERENCES source.work_package(id) ON DELETE CASCADE;


--
-- Name: relation relation_to_work_package_id_fkey; Type: FK CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.relation
    ADD CONSTRAINT relation_to_work_package_id_fkey FOREIGN KEY (to_work_package_id) REFERENCES source.work_package(id) ON DELETE CASCADE;


--
-- Name: work_package_link work_package_link_work_package_id_fkey; Type: FK CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.work_package_link
    ADD CONSTRAINT work_package_link_work_package_id_fkey FOREIGN KEY (work_package_id) REFERENCES source.work_package(id) ON DELETE CASCADE;


--
-- Name: work_package work_package_project_id_fkey; Type: FK CONSTRAINT; Schema: source; Owner: -
--

ALTER TABLE ONLY source.work_package
    ADD CONSTRAINT work_package_project_id_fkey FOREIGN KEY (project_id) REFERENCES source.project(id) ON DELETE CASCADE;
