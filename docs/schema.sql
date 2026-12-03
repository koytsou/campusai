--
-- PostgreSQL database dump
--

\restrict fuEbJnTkXWj26VDv4meQ3QmiqjMpgjBZpt4I2bj4vhwWVTxBfP7NRVerTPYA09S

-- Dumped from database version 16.11 (Debian 16.11-1.pgdg12+1)
-- Dumped by pg_dump version 16.11 (Debian 16.11-1.pgdg12+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: vector; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;


--
-- Name: EXTENSION vector; Type: COMMENT; Schema: -; Owner: 
--

COMMENT ON EXTENSION vector IS 'vector data type and ivfflat and hnsw access methods';


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO campusai;

--
-- Name: chat_messages; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.chat_messages (
    id integer NOT NULL,
    user_id integer NOT NULL,
    role character varying(16) NOT NULL,
    content text NOT NULL,
    mode character varying(16),
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.chat_messages OWNER TO campusai;

--
-- Name: chat_messages_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.chat_messages_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.chat_messages_id_seq OWNER TO campusai;

--
-- Name: chat_messages_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.chat_messages_id_seq OWNED BY public.chat_messages.id;


--
-- Name: course_skills; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.course_skills (
    id integer NOT NULL,
    course_id integer NOT NULL,
    skill_id integer NOT NULL,
    weight double precision DEFAULT 0.2 NOT NULL,
    level character varying
);


ALTER TABLE public.course_skills OWNER TO campusai;

--
-- Name: course_skills_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.course_skills_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.course_skills_id_seq OWNER TO campusai;

--
-- Name: course_skills_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.course_skills_id_seq OWNED BY public.course_skills.id;


--
-- Name: courses; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.courses (
    id integer NOT NULL,
    program_id integer NOT NULL,
    code character varying NOT NULL,
    title character varying NOT NULL,
    description text,
    semester integer NOT NULL,
    ects integer NOT NULL
);


ALTER TABLE public.courses OWNER TO campusai;

--
-- Name: courses_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.courses_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.courses_id_seq OWNER TO campusai;

--
-- Name: courses_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.courses_id_seq OWNED BY public.courses.id;


--
-- Name: departments; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.departments (
    id integer NOT NULL,
    university_id integer NOT NULL,
    code character varying NOT NULL,
    name character varying NOT NULL
);


ALTER TABLE public.departments OWNER TO campusai;

--
-- Name: departments_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.departments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.departments_id_seq OWNER TO campusai;

--
-- Name: departments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.departments_id_seq OWNED BY public.departments.id;


--
-- Name: document_chunks; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.document_chunks (
    id integer NOT NULL,
    document_id integer NOT NULL,
    course_id integer NOT NULL,
    chunk_index integer NOT NULL,
    content text NOT NULL,
    embedding_oa public.vector(1536)
);


ALTER TABLE public.document_chunks OWNER TO campusai;

--
-- Name: document_chunks_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.document_chunks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.document_chunks_id_seq OWNER TO campusai;

--
-- Name: document_chunks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.document_chunks_id_seq OWNED BY public.document_chunks.id;


--
-- Name: documents; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.documents (
    id integer NOT NULL,
    title character varying NOT NULL,
    content text NOT NULL,
    embedding public.vector(384),
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    embedding_oa public.vector(1536),
    course_id integer,
    mime_type character varying,
    source_type character varying,
    doc_type character varying,
    is_syllabus boolean DEFAULT false NOT NULL,
    extracted_text text,
    source_kind character varying(16) DEFAULT 'text'::character varying NOT NULL,
    original_filename character varying,
    file_path text,
    size_bytes integer
);


ALTER TABLE public.documents OWNER TO campusai;

--
-- Name: documents_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.documents_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.documents_id_seq OWNER TO campusai;

--
-- Name: documents_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.documents_id_seq OWNED BY public.documents.id;


--
-- Name: enrollments; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.enrollments (
    id integer NOT NULL,
    user_id integer NOT NULL,
    course_id integer NOT NULL,
    status character varying NOT NULL,
    grade double precision,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.enrollments OWNER TO campusai;

--
-- Name: enrollments_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.enrollments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.enrollments_id_seq OWNER TO campusai;

--
-- Name: enrollments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.enrollments_id_seq OWNED BY public.enrollments.id;


--
-- Name: prerequisites; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.prerequisites (
    id integer NOT NULL,
    course_id integer NOT NULL,
    prereq_course_id integer NOT NULL
);


ALTER TABLE public.prerequisites OWNER TO campusai;

--
-- Name: prerequisites_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.prerequisites_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.prerequisites_id_seq OWNER TO campusai;

--
-- Name: prerequisites_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.prerequisites_id_seq OWNED BY public.prerequisites.id;


--
-- Name: programs; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.programs (
    id integer NOT NULL,
    code character varying NOT NULL,
    title character varying NOT NULL,
    description text,
    ects_required integer NOT NULL,
    department_id integer
);


ALTER TABLE public.programs OWNER TO campusai;

--
-- Name: programs_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.programs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.programs_id_seq OWNER TO campusai;

--
-- Name: programs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.programs_id_seq OWNED BY public.programs.id;


--
-- Name: quiz_attempts; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.quiz_attempts (
    id integer NOT NULL,
    quiz_id integer NOT NULL,
    user_id integer NOT NULL,
    answers jsonb NOT NULL,
    score double precision NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    results jsonb NOT NULL
);


ALTER TABLE public.quiz_attempts OWNER TO campusai;

--
-- Name: quiz_attempts_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.quiz_attempts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.quiz_attempts_id_seq OWNER TO campusai;

--
-- Name: quiz_attempts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.quiz_attempts_id_seq OWNED BY public.quiz_attempts.id;


--
-- Name: quiz_questions; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.quiz_questions (
    id integer NOT NULL,
    quiz_id integer NOT NULL,
    question_text character varying NOT NULL,
    options jsonb NOT NULL,
    correct_option character varying NOT NULL,
    explanation character varying,
    topic character varying,
    created_at timestamp with time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.quiz_questions OWNER TO campusai;

--
-- Name: quiz_questions_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.quiz_questions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.quiz_questions_id_seq OWNER TO campusai;

--
-- Name: quiz_questions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.quiz_questions_id_seq OWNED BY public.quiz_questions.id;


--
-- Name: quizzes; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.quizzes (
    id integer NOT NULL,
    user_id integer NOT NULL,
    course_id integer NOT NULL,
    difficulty character varying NOT NULL,
    num_questions integer NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    difficulty_reason character varying,
    mode character varying NOT NULL,
    revision_topics jsonb NOT NULL
);


ALTER TABLE public.quizzes OWNER TO campusai;

--
-- Name: quizzes_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.quizzes_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.quizzes_id_seq OWNER TO campusai;

--
-- Name: quizzes_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.quizzes_id_seq OWNED BY public.quizzes.id;


--
-- Name: refresh_tokens; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.refresh_tokens (
    id integer NOT NULL,
    user_id integer NOT NULL,
    token_hash character varying NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    revoked boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    revoked_at timestamp with time zone
);


ALTER TABLE public.refresh_tokens OWNER TO campusai;

--
-- Name: refresh_tokens_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.refresh_tokens_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.refresh_tokens_id_seq OWNER TO campusai;

--
-- Name: refresh_tokens_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.refresh_tokens_id_seq OWNED BY public.refresh_tokens.id;


--
-- Name: skills; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.skills (
    id integer NOT NULL,
    name character varying NOT NULL,
    slug character varying NOT NULL,
    category character varying,
    aliases jsonb DEFAULT '[]'::jsonb NOT NULL,
    description text
);


ALTER TABLE public.skills OWNER TO campusai;

--
-- Name: skills_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.skills_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.skills_id_seq OWNER TO campusai;

--
-- Name: skills_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.skills_id_seq OWNED BY public.skills.id;


--
-- Name: universities; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.universities (
    id integer NOT NULL,
    code character varying NOT NULL,
    name character varying NOT NULL
);


ALTER TABLE public.universities OWNER TO campusai;

--
-- Name: universities_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.universities_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.universities_id_seq OWNER TO campusai;

--
-- Name: universities_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.universities_id_seq OWNED BY public.universities.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: campusai
--

CREATE TABLE public.users (
    id integer NOT NULL,
    email character varying NOT NULL,
    hashed_password character varying NOT NULL,
    role character varying NOT NULL,
    last_course_id integer,
    last_intent character varying(32),
    last_entity_type character varying(32),
    last_entity_id integer,
    program_id integer
);


ALTER TABLE public.users OWNER TO campusai;

--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: campusai
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.users_id_seq OWNER TO campusai;

--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: campusai
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: chat_messages id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.chat_messages ALTER COLUMN id SET DEFAULT nextval('public.chat_messages_id_seq'::regclass);


--
-- Name: course_skills id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.course_skills ALTER COLUMN id SET DEFAULT nextval('public.course_skills_id_seq'::regclass);


--
-- Name: courses id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.courses ALTER COLUMN id SET DEFAULT nextval('public.courses_id_seq'::regclass);


--
-- Name: departments id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.departments ALTER COLUMN id SET DEFAULT nextval('public.departments_id_seq'::regclass);


--
-- Name: document_chunks id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.document_chunks ALTER COLUMN id SET DEFAULT nextval('public.document_chunks_id_seq'::regclass);


--
-- Name: documents id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.documents ALTER COLUMN id SET DEFAULT nextval('public.documents_id_seq'::regclass);


--
-- Name: enrollments id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.enrollments ALTER COLUMN id SET DEFAULT nextval('public.enrollments_id_seq'::regclass);


--
-- Name: prerequisites id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.prerequisites ALTER COLUMN id SET DEFAULT nextval('public.prerequisites_id_seq'::regclass);


--
-- Name: programs id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.programs ALTER COLUMN id SET DEFAULT nextval('public.programs_id_seq'::regclass);


--
-- Name: quiz_attempts id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quiz_attempts ALTER COLUMN id SET DEFAULT nextval('public.quiz_attempts_id_seq'::regclass);


--
-- Name: quiz_questions id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quiz_questions ALTER COLUMN id SET DEFAULT nextval('public.quiz_questions_id_seq'::regclass);


--
-- Name: quizzes id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quizzes ALTER COLUMN id SET DEFAULT nextval('public.quizzes_id_seq'::regclass);


--
-- Name: refresh_tokens id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.refresh_tokens ALTER COLUMN id SET DEFAULT nextval('public.refresh_tokens_id_seq'::regclass);


--
-- Name: skills id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.skills ALTER COLUMN id SET DEFAULT nextval('public.skills_id_seq'::regclass);


--
-- Name: universities id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.universities ALTER COLUMN id SET DEFAULT nextval('public.universities_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: chat_messages chat_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_pkey PRIMARY KEY (id);


--
-- Name: course_skills course_skills_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.course_skills
    ADD CONSTRAINT course_skills_pkey PRIMARY KEY (id);


--
-- Name: courses courses_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.courses
    ADD CONSTRAINT courses_pkey PRIMARY KEY (id);


--
-- Name: departments departments_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_pkey PRIMARY KEY (id);


--
-- Name: document_chunks document_chunks_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_pkey PRIMARY KEY (id);


--
-- Name: documents documents_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_pkey PRIMARY KEY (id);


--
-- Name: enrollments enrollments_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.enrollments
    ADD CONSTRAINT enrollments_pkey PRIMARY KEY (id);


--
-- Name: prerequisites prerequisites_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT prerequisites_pkey PRIMARY KEY (id);


--
-- Name: programs programs_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.programs
    ADD CONSTRAINT programs_pkey PRIMARY KEY (id);


--
-- Name: quiz_attempts quiz_attempts_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quiz_attempts
    ADD CONSTRAINT quiz_attempts_pkey PRIMARY KEY (id);


--
-- Name: quiz_questions quiz_questions_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quiz_questions
    ADD CONSTRAINT quiz_questions_pkey PRIMARY KEY (id);


--
-- Name: quizzes quizzes_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quizzes
    ADD CONSTRAINT quizzes_pkey PRIMARY KEY (id);


--
-- Name: refresh_tokens refresh_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_pkey PRIMARY KEY (id);


--
-- Name: skills skills_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.skills
    ADD CONSTRAINT skills_pkey PRIMARY KEY (id);


--
-- Name: universities universities_code_key; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.universities
    ADD CONSTRAINT universities_code_key UNIQUE (code);


--
-- Name: universities universities_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.universities
    ADD CONSTRAINT universities_pkey PRIMARY KEY (id);


--
-- Name: courses uq_course_program_code; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.courses
    ADD CONSTRAINT uq_course_program_code UNIQUE (program_id, code);


--
-- Name: course_skills uq_course_skills_course_id_skill_id; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.course_skills
    ADD CONSTRAINT uq_course_skills_course_id_skill_id UNIQUE (course_id, skill_id);


--
-- Name: departments uq_department_university_code; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT uq_department_university_code UNIQUE (university_id, code);


--
-- Name: document_chunks uq_doc_chunk; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT uq_doc_chunk UNIQUE (document_id, chunk_index);


--
-- Name: prerequisites uq_prereq_pair; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT uq_prereq_pair UNIQUE (course_id, prereq_course_id);


--
-- Name: skills uq_skills_slug; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.skills
    ADD CONSTRAINT uq_skills_slug UNIQUE (slug);


--
-- Name: enrollments uq_user_course; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.enrollments
    ADD CONSTRAINT uq_user_course UNIQUE (user_id, course_id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: ix_chat_messages_created_at; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_chat_messages_created_at ON public.chat_messages USING btree (created_at);


--
-- Name: ix_chat_messages_user_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_chat_messages_user_id ON public.chat_messages USING btree (user_id);


--
-- Name: ix_course_skills_course_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_course_skills_course_id ON public.course_skills USING btree (course_id);


--
-- Name: ix_course_skills_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_course_skills_id ON public.course_skills USING btree (id);


--
-- Name: ix_course_skills_skill_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_course_skills_skill_id ON public.course_skills USING btree (skill_id);


--
-- Name: ix_courses_code; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_courses_code ON public.courses USING btree (code);


--
-- Name: ix_courses_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_courses_id ON public.courses USING btree (id);


--
-- Name: ix_courses_program_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_courses_program_id ON public.courses USING btree (program_id);


--
-- Name: ix_courses_semester; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_courses_semester ON public.courses USING btree (semester);


--
-- Name: ix_document_chunks_course_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_document_chunks_course_id ON public.document_chunks USING btree (course_id);


--
-- Name: ix_document_chunks_document_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_document_chunks_document_id ON public.document_chunks USING btree (document_id);


--
-- Name: ix_documents_course_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_documents_course_id ON public.documents USING btree (course_id);


--
-- Name: ix_documents_course_id_created_at; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_documents_course_id_created_at ON public.documents USING btree (course_id, created_at DESC);


--
-- Name: ix_documents_doc_type; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_documents_doc_type ON public.documents USING btree (doc_type);


--
-- Name: ix_documents_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_documents_id ON public.documents USING btree (id);


--
-- Name: ix_documents_is_syllabus; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_documents_is_syllabus ON public.documents USING btree (is_syllabus);


--
-- Name: ix_enrollments_course_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_enrollments_course_id ON public.enrollments USING btree (course_id);


--
-- Name: ix_enrollments_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_enrollments_id ON public.enrollments USING btree (id);


--
-- Name: ix_enrollments_status; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_enrollments_status ON public.enrollments USING btree (status);


--
-- Name: ix_enrollments_user_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_enrollments_user_id ON public.enrollments USING btree (user_id);


--
-- Name: ix_prerequisites_course_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_prerequisites_course_id ON public.prerequisites USING btree (course_id);


--
-- Name: ix_prerequisites_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_prerequisites_id ON public.prerequisites USING btree (id);


--
-- Name: ix_prerequisites_prereq_course_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_prerequisites_prereq_course_id ON public.prerequisites USING btree (prereq_course_id);


--
-- Name: ix_programs_code; Type: INDEX; Schema: public; Owner: campusai
--

CREATE UNIQUE INDEX ix_programs_code ON public.programs USING btree (code);


--
-- Name: ix_programs_department_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_programs_department_id ON public.programs USING btree (department_id);


--
-- Name: ix_programs_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_programs_id ON public.programs USING btree (id);


--
-- Name: ix_quiz_attempts_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_quiz_attempts_id ON public.quiz_attempts USING btree (id);


--
-- Name: ix_quiz_attempts_quiz_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_quiz_attempts_quiz_id ON public.quiz_attempts USING btree (quiz_id);


--
-- Name: ix_quiz_attempts_user_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_quiz_attempts_user_id ON public.quiz_attempts USING btree (user_id);


--
-- Name: ix_quiz_questions_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_quiz_questions_id ON public.quiz_questions USING btree (id);


--
-- Name: ix_quiz_questions_quiz_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_quiz_questions_quiz_id ON public.quiz_questions USING btree (quiz_id);


--
-- Name: ix_quizzes_course_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_quizzes_course_id ON public.quizzes USING btree (course_id);


--
-- Name: ix_quizzes_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_quizzes_id ON public.quizzes USING btree (id);


--
-- Name: ix_quizzes_user_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_quizzes_user_id ON public.quizzes USING btree (user_id);


--
-- Name: ix_refresh_tokens_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_refresh_tokens_id ON public.refresh_tokens USING btree (id);


--
-- Name: ix_refresh_tokens_token_hash; Type: INDEX; Schema: public; Owner: campusai
--

CREATE UNIQUE INDEX ix_refresh_tokens_token_hash ON public.refresh_tokens USING btree (token_hash);


--
-- Name: ix_refresh_tokens_user_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_refresh_tokens_user_id ON public.refresh_tokens USING btree (user_id);


--
-- Name: ix_refresh_tokens_user_id_revoked; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_refresh_tokens_user_id_revoked ON public.refresh_tokens USING btree (user_id, revoked);


--
-- Name: ix_skills_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_skills_id ON public.skills USING btree (id);


--
-- Name: ix_skills_slug; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_skills_slug ON public.skills USING btree (slug);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: campusai
--

CREATE UNIQUE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_users_id ON public.users USING btree (id);


--
-- Name: ix_users_program_id; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_users_program_id ON public.users USING btree (program_id);


--
-- Name: ix_users_role; Type: INDEX; Schema: public; Owner: campusai
--

CREATE INDEX ix_users_role ON public.users USING btree (role);


--
-- Name: chat_messages chat_messages_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.chat_messages
    ADD CONSTRAINT chat_messages_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: course_skills course_skills_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.course_skills
    ADD CONSTRAINT course_skills_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: course_skills course_skills_skill_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.course_skills
    ADD CONSTRAINT course_skills_skill_id_fkey FOREIGN KEY (skill_id) REFERENCES public.skills(id) ON DELETE CASCADE;


--
-- Name: courses courses_program_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.courses
    ADD CONSTRAINT courses_program_id_fkey FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE CASCADE;


--
-- Name: departments departments_university_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_university_id_fkey FOREIGN KEY (university_id) REFERENCES public.universities(id) ON DELETE CASCADE;


--
-- Name: document_chunks document_chunks_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: document_chunks document_chunks_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT document_chunks_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE CASCADE;


--
-- Name: enrollments enrollments_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.enrollments
    ADD CONSTRAINT enrollments_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: enrollments enrollments_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.enrollments
    ADD CONSTRAINT enrollments_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: documents fk_documents_course_id; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT fk_documents_course_id FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE SET NULL;


--
-- Name: programs fk_programs_department_id; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.programs
    ADD CONSTRAINT fk_programs_department_id FOREIGN KEY (department_id) REFERENCES public.departments(id) ON DELETE SET NULL;


--
-- Name: users fk_users_last_course_id_courses; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT fk_users_last_course_id_courses FOREIGN KEY (last_course_id) REFERENCES public.courses(id);


--
-- Name: users fk_users_program_id; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT fk_users_program_id FOREIGN KEY (program_id) REFERENCES public.programs(id) ON DELETE SET NULL;


--
-- Name: prerequisites prerequisites_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT prerequisites_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: prerequisites prerequisites_prereq_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.prerequisites
    ADD CONSTRAINT prerequisites_prereq_course_id_fkey FOREIGN KEY (prereq_course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: quiz_attempts quiz_attempts_quiz_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quiz_attempts
    ADD CONSTRAINT quiz_attempts_quiz_id_fkey FOREIGN KEY (quiz_id) REFERENCES public.quizzes(id) ON DELETE CASCADE;


--
-- Name: quiz_attempts quiz_attempts_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quiz_attempts
    ADD CONSTRAINT quiz_attempts_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: quiz_questions quiz_questions_quiz_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quiz_questions
    ADD CONSTRAINT quiz_questions_quiz_id_fkey FOREIGN KEY (quiz_id) REFERENCES public.quizzes(id) ON DELETE CASCADE;


--
-- Name: quizzes quizzes_course_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quizzes
    ADD CONSTRAINT quizzes_course_id_fkey FOREIGN KEY (course_id) REFERENCES public.courses(id) ON DELETE CASCADE;


--
-- Name: quizzes quizzes_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.quizzes
    ADD CONSTRAINT quizzes_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: refresh_tokens refresh_tokens_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: campusai
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict fuEbJnTkXWj26VDv4meQ3QmiqjMpgjBZpt4I2bj4vhwWVTxBfP7NRVerTPYA09S

