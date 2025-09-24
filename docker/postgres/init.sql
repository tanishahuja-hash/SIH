-- Initialize PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;

-- Create database schema
CREATE SCHEMA IF NOT EXISTS fra_atlas;

-- Set search path
SET search_path = fra_atlas, public;

-- Create users table
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    role VARCHAR(50) NOT NULL DEFAULT 'USER',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create states table
CREATE TABLE IF NOT EXISTS states (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    code VARCHAR(10) UNIQUE NOT NULL,
    geometry GEOMETRY(MULTIPOLYGON, 4326),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create districts table
CREATE TABLE IF NOT EXISTS districts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    state_id UUID NOT NULL REFERENCES states(id),
    name VARCHAR(255) NOT NULL,
    code VARCHAR(10) NOT NULL,
    geometry GEOMETRY(MULTIPOLYGON, 4326),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create villages table
CREATE TABLE IF NOT EXISTS villages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    district_id UUID NOT NULL REFERENCES districts(id),
    name VARCHAR(255) NOT NULL,
    code VARCHAR(20),
    population INTEGER,
    tribal_population INTEGER,
    geometry GEOMETRY(MULTIPOLYGON, 4326),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create government schemes table
CREATE TABLE IF NOT EXISTS government_schemes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    scheme_type VARCHAR(100),
    eligibility_criteria JSONB,
    benefits JSONB,
    ministry VARCHAR(255),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create FRA claims table
CREATE TABLE IF NOT EXISTS fra_claims (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_number VARCHAR(100) UNIQUE NOT NULL,
    holder_name VARCHAR(255) NOT NULL,
    village_id UUID NOT NULL REFERENCES villages(id),
    claim_type VARCHAR(10) NOT NULL CHECK (claim_type IN ('IFR', 'CFR')),
    area_hectares DECIMAL(10, 4) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'UNDER_REVIEW')),
    geometry GEOMETRY(MULTIPOLYGON, 4326),
    submission_date TIMESTAMP WITH TIME ZONE,
    approval_date TIMESTAMP WITH TIME ZONE,
    rejection_reason TEXT,
    documents JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create detected assets table
CREATE TABLE IF NOT EXISTS detected_assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_type VARCHAR(50) NOT NULL CHECK (asset_type IN ('AGRICULTURE', 'FOREST', 'WATER_BODY', 'SETTLEMENT', 'INFRASTRUCTURE')),
    village_id UUID NOT NULL REFERENCES villages(id),
    detection_date TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    confidence_score FLOAT NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    geometry GEOMETRY(MULTIPOLYGON, 4326),
    satellite_source VARCHAR(50),
    image_date TIMESTAMP WITH TIME ZONE,
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create scheme eligibility table
CREATE TABLE IF NOT EXISTS scheme_eligibility (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fra_claim_id UUID NOT NULL REFERENCES fra_claims(id),
    scheme_id UUID NOT NULL REFERENCES government_schemes(id),
    eligibility_score FLOAT NOT NULL CHECK (eligibility_score >= 0 AND eligibility_score <= 1),
    recommendation_date TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    status VARCHAR(20) NOT NULL DEFAULT 'RECOMMENDED' CHECK (status IN ('RECOMMENDED', 'APPLIED', 'APPROVED', 'REJECTED')),
    priority_score FLOAT,
    recommendation_reasons JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(fra_claim_id, scheme_id)
);

-- Create document processing jobs table
CREATE TABLE IF NOT EXISTS document_processing_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id VARCHAR(255) UNIQUE NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500),
    file_type VARCHAR(50),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')),
    confidence_score FLOAT,
    extracted_data JSONB,
    error_message TEXT,
    processing_started_at TIMESTAMP WITH TIME ZONE,
    processing_completed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create spatial indexes
CREATE INDEX IF NOT EXISTS idx_states_geometry ON states USING GIST (geometry);
CREATE INDEX IF NOT EXISTS idx_districts_geometry ON districts USING GIST (geometry);
CREATE INDEX IF NOT EXISTS idx_villages_geometry ON villages USING GIST (geometry);
CREATE INDEX IF NOT EXISTS idx_fra_claims_geometry ON fra_claims USING GIST (geometry);
CREATE INDEX IF NOT EXISTS idx_detected_assets_geometry ON detected_assets USING GIST (geometry);

-- Create regular indexes
CREATE INDEX IF NOT EXISTS idx_fra_claims_village_id ON fra_claims (village_id);
CREATE INDEX IF NOT EXISTS idx_fra_claims_status ON fra_claims (status);
CREATE INDEX IF NOT EXISTS idx_detected_assets_village_id ON detected_assets (village_id);
CREATE INDEX IF NOT EXISTS idx_detected_assets_type ON detected_assets (asset_type);
CREATE INDEX IF NOT EXISTS idx_scheme_eligibility_fra_claim ON scheme_eligibility (fra_claim_id);
CREATE INDEX IF NOT EXISTS idx_scheme_eligibility_scheme ON scheme_eligibility (scheme_id);

-- Insert sample data for development
INSERT INTO states (name, code) VALUES 
    ('Odisha', 'OR'),
    ('Chhattisgarh', 'CG'),
    ('Jharkhand', 'JH'),
    ('Andhra Pradesh', 'AP'),
    ('Telangana', 'TG')
ON CONFLICT (code) DO NOTHING;

INSERT INTO government_schemes (name, description, scheme_type, ministry, eligibility_criteria, benefits) VALUES 
    ('Pradhan Mantri Awas Yojana', 'Housing for All scheme', 'HOUSING', 'Ministry of Housing and Urban Affairs', 
     '{"income_limit": 600000, "land_ownership": true}', 
     '{"subsidy_amount": 267000, "loan_tenure": 20}'),
    ('Mahatma Gandhi NREGA', 'Rural employment guarantee scheme', 'EMPLOYMENT', 'Ministry of Rural Development',
     '{"rural_household": true, "adult_members": 1}',
     '{"wage_per_day": 200, "guaranteed_days": 100}'),
    ('Pradhan Mantri Fasal Bima Yojana', 'Crop insurance scheme', 'AGRICULTURE', 'Ministry of Agriculture',
     '{"farmer": true, "crop_cultivation": true}',
     '{"insurance_coverage": "comprehensive", "premium_subsidy": "50%"}'
    )
ON CONFLICT (name) DO NOTHING;