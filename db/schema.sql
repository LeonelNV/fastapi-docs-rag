CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS chunks (
  id            text PRIMARY KEY,  -- "tutorial/cors.md#use-corsmiddleware:0"
  page          text NOT NULL,
  title         text NOT NULL,
  heading_path  text NOT NULL,     -- "CORS > Use CORSMiddleware"; text, not an array (RDS Data API)
  anchor        text NOT NULL,
  part          integer NOT NULL,
  url           text NOT NULL,
  content       text NOT NULL,
  content_hash  text NOT NULL,
  source_commit text NOT NULL,
  embedding     vector(768),       -- filled in phase 2
  search        tsvector GENERATED ALWAYS AS
                (to_tsvector('english', heading_path || ' ' || content)) STORED,
  UNIQUE (page, anchor, part)
);
