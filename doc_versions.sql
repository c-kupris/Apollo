-- Table to track document versions
CREATE TABLE document_versions (
    id SERIAL PRIMARY KEY,
    document_type VARCHAR(10) NOT NULL, -- 'TOS' or 'EULA'
    version VARCHAR(10) NOT NULL,
    content TEXT NOT NULL, -- Optional: store full document content
    effective_date TIMESTAMP DEFAULT NOW()
);

-- Update document_signatures table to link to version
ALTER TABLE document_signatures
ADD COLUMN document_version_id INT REFERENCES document_versions(id);

INSERT INTO document_versions (document_type, version, content)
VALUES ('TOS', '1.1', 'Updated Apollo AI Terms...');
