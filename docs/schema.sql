CREATE TABLE users (
	id SERIAL NOT NULL,
	name VARCHAR(100) NOT NULL,
	email VARCHAR(254) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	role VARCHAR(20) NOT NULL,
	active BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CHECK (role in ('admin','manager','developer'))
);

CREATE TABLE projects (
	id SERIAL NOT NULL,
	name VARCHAR(150) NOT NULL,
	description TEXT NOT NULL,
	manager_id INTEGER NOT NULL,
	start_date DATE NOT NULL,
	end_date DATE NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CHECK (end_date >= start_date),
	CHECK (status in ('Planning','Active','On Hold','Completed')),
	FOREIGN KEY(manager_id) REFERENCES users (id)
);

CREATE TABLE project_members (
	project_id INTEGER NOT NULL,
	user_id INTEGER NOT NULL,
	PRIMARY KEY (project_id, user_id),
	FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE,
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE tasks (
	id SERIAL NOT NULL,
	title VARCHAR(200) NOT NULL,
	description TEXT NOT NULL,
	project_id INTEGER NOT NULL,
	assignee_id INTEGER NOT NULL,
	priority VARCHAR(10) NOT NULL,
	status VARCHAR(20) NOT NULL,
	start_date DATE NOT NULL,
	due_date DATE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CHECK (due_date >= start_date),
	CHECK (priority in ('Low','Medium','High','Critical')),
	CHECK (status in ('Pending','In Progress','In Review','Completed')),
	FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE,
	FOREIGN KEY(assignee_id) REFERENCES users (id)
);

CREATE TABLE activity_logs (
	id SERIAL NOT NULL,
	task_id INTEGER NOT NULL,
	actor_id INTEGER NOT NULL,
	action VARCHAR(40) NOT NULL,
	detail TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(task_id) REFERENCES tasks (id) ON DELETE CASCADE,
	FOREIGN KEY(actor_id) REFERENCES users (id)
);

CREATE TABLE comments (
	id SERIAL NOT NULL,
	task_id INTEGER NOT NULL,
	author_id INTEGER NOT NULL,
	body TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(task_id) REFERENCES tasks (id) ON DELETE CASCADE,
	FOREIGN KEY(author_id) REFERENCES users (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE INDEX ix_users_role ON users (role);

CREATE INDEX ix_projects_manager_id ON projects (manager_id);

CREATE INDEX ix_projects_name ON projects (name);

CREATE INDEX ix_projects_status ON projects (status);

CREATE INDEX ix_project_members_user_id ON project_members (user_id);

CREATE INDEX ix_tasks_assignee_id ON tasks (assignee_id);

CREATE INDEX ix_tasks_assignee_status ON tasks (assignee_id, status);

CREATE INDEX ix_tasks_due_date ON tasks (due_date);

CREATE INDEX ix_tasks_priority ON tasks (priority);

CREATE INDEX ix_tasks_project_id ON tasks (project_id);

CREATE INDEX ix_tasks_project_status ON tasks (project_id, status);

CREATE INDEX ix_tasks_title ON tasks (title);

CREATE INDEX ix_activity_logs_task_id ON activity_logs (task_id);

CREATE INDEX ix_comments_task_id ON comments (task_id);
