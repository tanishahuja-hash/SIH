# Asset Mapping Module & Decision Support System Design

## Overview

The FRA Atlas & WebGIS Decision Support System is a comprehensive platform designed to digitize and modernize Forest Rights Act (FRA) management for tribal communities in India. This design document outlines the architecture and implementation strategy for the Asset Mapping Module, Decision Support System, Interactive Map Interface, Dashboard & Admin UI, Frontend API Integration, and Deployment & DevOps components.

**Core Value Proposition**: Combines AI-powered document processing, satellite imagery analysis, and interactive WebGIS capabilities to provide evidence-based FRA implementation guidance and decision support.

**Target Users**: Forest Department Officials, Tribal Community Members, Government Administrators, Policy Makers, and Field Officers.

## Technology Stack & Dependencies

### Backend Stack
- **Framework**: FastAPI (Python 3.9+)
- **Database**: PostgreSQL with PostGIS extension
- **Cache**: Redis for session management and temporary data
- **Message Queue**: Celery with RabbitMQ for background processing
- **Storage**: MinIO for document and asset storage
- **Container**: Docker with Kubernetes orchestration

### Frontend Stack
- **Framework**: React 18 with TypeScript
- **Maps**: Leaflet with custom plugins
- **Styling**: Tailwind CSS with Material-UI components
- **State Management**: Redux Toolkit with RTK Query

### AI/ML Components
- **OCR**: Tesseract 5.0, EasyOCR, TrOCR
- **NLP**: SpaCy with custom FRA entity models
- **Computer Vision**: YOLOv8, U-Net, ResNet-50
- **Satellite Processing**: Google Earth Engine API

## Architecture

### System Architecture Overview

```mermaid
graph TB
    subgraph "Frontend Layer"
        A[React App] --> B[Map Interface]
        A --> C[Dashboard]
        A --> D[Admin Panel]
    end
    
    subgraph "API Gateway"
        E[FastAPI Gateway]
    end
    
    subgraph "Core Services"
        F[Asset Detection Service]
        G[Decision Support Service]
        H[Spatial Query Service]
        I[Document Processing Service]
    end
    
    subgraph "AI/ML Pipeline"
        J[Computer Vision Models]
        K[NLP/NER Models]
        L[Recommendation Engine]
    end
    
    subgraph "Data Layer"
        M[PostgreSQL + PostGIS]
        N[Redis Cache]
        O[MinIO Storage]
    end
    
    subgraph "External APIs"
        P[Google Earth Engine]
        Q[Government Scheme APIs]
    end
    
    A --> E
    E --> F
    E --> G
    E --> H
    E --> I
    F --> J
    G --> L
    I --> K
    F --> P
    G --> Q
    F --> M
    G --> M
    H --> M
    I --> M
    E --> N
    F --> O
    I --> O
```

### Data Flow Architecture

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant API as FastAPI
    participant AS as Asset Service
    participant DS as Decision Service
    participant CV as Computer Vision
    participant DB as Database
    participant GEE as Google Earth Engine
    
    U->>F: Request village analysis
    F->>API: POST /assets/analyze/{village_id}
    API->>AS: Initialize asset detection
    AS->>GEE: Fetch satellite imagery
    GEE-->>AS: Return imagery data
    AS->>CV: Process with AI models
    CV-->>AS: Detected assets
    AS->>DB: Store detected assets
    AS->>DS: Trigger scheme analysis
    DS->>DB: Query FRA claims & assets
    DS-->>API: Return recommendations
    API-->>F: Asset analysis results
    F-->>U: Display mapped assets & recommendations
```

## Asset Mapping Module

### Computer Vision Pipeline

#### Satellite Image Processing Workflow

```mermaid
flowchart TD
    A[Satellite Image Input] --> B[Preprocessing]
    B --> C[Cloud Masking]
    C --> D[Normalization]
    D --> E[Multi-Model Detection]
    
    E --> F[YOLOv8 Object Detection]
    E --> G[U-Net Segmentation]
    E --> H[ResNet-50 Classification]
    
    F --> I[Asset Boundaries]
    G --> J[Land Cover Masks]
    H --> K[Asset Classification]
    
    I --> L[Geometry Processing]
    J --> L
    K --> L
    
    L --> M[Confidence Scoring]
    M --> N[Validation & Filtering]
    N --> O[PostGIS Storage]
```

#### Asset Detection Models Configuration

| Model Type | Use Case | Input Size | Confidence Threshold |
|------------|----------|------------|---------------------|
| YOLOv8 | Infrastructure Detection | 640x640 | 0.7 |
| U-Net | Forest/Agriculture Segmentation | 512x512 | 0.8 |
| ResNet-50 | Asset Classification | 224x224 | 0.75 |

#### Asset Type Classification Schema

```mermaid
classDiagram
    class AssetType {
        <<enumeration>>
        AGRICULTURE
        FOREST
        WATER_BODY
        SETTLEMENT
        INFRASTRUCTURE
    }
    
    class DetectedAsset {
        +UUID id
        +AssetType asset_type
        +UUID village_id
        +DateTime detection_date
        +Float confidence_score
        +MultiPolygon geometry
        +String satellite_source
        +DateTime image_date
        +JSONB metadata
        +calculateArea() Float
        +getConfidencePercentage() Float
        +isHighConfidence() Boolean
    }
    
    class AssetMetadata {
        +Float area_hectares
        +Float area_acres
        +String land_use_category
        +String vegetation_index
        +Dict spectral_bands
        +String processing_version
    }
    
    DetectedAsset --> AssetType
    DetectedAsset --> AssetMetadata
```

### Processing Pipeline Implementation

#### Satellite Image Acquisition

```mermaid
graph LR
    A[Village Boundary] --> B[Google Earth Engine Query]
    B --> C[Sentinel-2 Images]
    B --> D[Landsat-8 Images]
    C --> E[Cloud Coverage Filter]
    D --> E
    E --> F[Date Range Filter]
    F --> G[Image Collection]
    G --> H[Composite Generation]
    H --> I[Asset Detection Pipeline]
```

#### Multi-Scale Detection Strategy

| Scale Level | Pixel Resolution | Detection Target | Model Used |
|-------------|------------------|------------------|------------|
| Macro | 10m/pixel | Large Infrastructure | YOLOv8-L |
| Meso | 5m/pixel | Forest Patches | U-Net |
| Micro | 2m/pixel | Small Settlements | YOLOv8-S |

### Asset Validation Framework

#### Confidence Scoring Algorithm

| Factor | Weight | Calculation Method |
|--------|--------|-------------------|
| Model Confidence | 40% | Raw model output |
| Geometric Consistency | 25% | Shape analysis |
| Spectral Validation | 20% | Band ratio checks |
| Temporal Consistency | 15% | Multi-date comparison |

#### Quality Assurance Metrics

```mermaid
pie title Asset Detection Quality Metrics
    "High Confidence (≥0.8)" : 65
    "Medium Confidence (0.6-0.8)" : 25
    "Low Confidence (<0.6)" : 10
```

## Decision Support System

### Scheme Convergence Architecture

#### Government Scheme Integration

```mermaid
graph TD
    A[FRA Claim Data] --> B[Asset Mapping Results]
    B --> C[Eligibility Assessment Engine]
    
    C --> D[MGNREGA Schemes]
    C --> E[Forest Development Schemes]
    C --> F[Tribal Welfare Schemes]
    C --> G[Agricultural Schemes]
    
    D --> H[Recommendation Engine]
    E --> H
    F --> H
    G --> H
    
    H --> I[Prioritized Recommendations]
    I --> J[Implementation Timeline]
    I --> K[Resource Requirements]
    I --> L[Impact Assessment]
```

#### Recommendation Engine Logic

```mermaid
flowchart TD
    A[Village Profile] --> B[Asset Assessment]
    B --> C[Scheme Eligibility Matrix]
    
    C --> D{Forest Cover > 60%?}
    D -->|Yes| E[Forest Development Priority]
    D -->|No| F[Agriculture Focus]
    
    E --> G[JFM Schemes]
    F --> H[MGNREGA Works]
    
    G --> I[Calculate Benefit Score]
    H --> I
    
    I --> J[Priority Ranking]
    J --> K[Resource Allocation]
    K --> L[Implementation Plan]
```

### Eligibility Assessment Engine

#### Multi-Criteria Decision Matrix

| Criteria | Weight | Measurement Method |
|----------|--------|--------------------|
| Forest Cover Percentage | 30% | Satellite analysis |
| Tribal Population Density | 25% | Census data |
| Existing Infrastructure | 20% | Asset detection |
| Economic Indicators | 15% | Government data |
| Environmental Sensitivity | 10% | Ecological assessment |

#### Scheme Matching Algorithm

```mermaid
classDiagram
    class SchemeEligibility {
        +UUID village_id
        +UUID scheme_id
        +Float eligibility_score
        +Dict criteria_scores
        +String[] missing_requirements
        +calculateEligibility() Float
        +validateCriteria() Boolean
    }
    
    class RecommendationEngine {
        +generateRecommendations(village_id) List~Recommendation~
        +calculateBenefitScore(scheme, village) Float
        +prioritizeSchemes(recommendations) List~Recommendation~
        +assessImplementationFeasibility() Float
    }
    
    class Recommendation {
        +UUID scheme_id
        +String scheme_name
        +Float benefit_score
        +Float implementation_cost
        +Integer priority_rank
        +String[] required_actions
        +Dict timeline
    }
    
    RecommendationEngine --> SchemeEligibility
    RecommendationEngine --> Recommendation
```

### Decision Support Workflow

#### Real-time Analysis Pipeline

```mermaid
sequenceDiagram
    participant Officer as Field Officer
    participant System as Decision System
    participant AI as AI Engine
    participant DB as Database
    participant Gov as Govt APIs
    
    Officer->>System: Request village analysis
    System->>AI: Analyze assets & claims
    System->>DB: Fetch historical data
    System->>Gov: Check scheme availability
    
    AI-->>System: Asset analysis results
    DB-->>System: Historical trends
    Gov-->>System: Scheme eligibility
    
    System->>System: Generate recommendations
    System-->>Officer: Decision support report
```

## Interactive Map Interface

### Leaflet Integration Architecture

#### Map Component Hierarchy

```mermaid
graph TD
    A[MapContainer] --> B[LayerControl]
    A --> C[FeatureGroups]
    A --> D[MapControls]
    
    B --> E[BaseLayerGroup]
    B --> F[OverlayLayerGroup]
    
    C --> G[AssetsLayer]
    C --> H[FRAClaimsLayer]
    C --> I[AdministrativeLayer]
    C --> J[SatelliteLayer]
    
    D --> K[ZoomControl]
    D --> L[ScaleControl]
    D --> M[SearchControl]
    D --> N[DrawingControl]
    D --> O[MeasurementControl]
```

#### Layer Management System

| Layer Type | Data Source | Update Frequency | Rendering Style |
|------------|-------------|------------------|-----------------|
| Administrative Boundaries | PostGIS | Static | Polygon outline |
| FRA Claims | Real-time API | Live | Choropleth |
| Detected Assets | ML Pipeline | Daily | Point/Polygon clusters |
| Satellite Imagery | Google Earth Engine | Weekly | Raster tiles |

### Spatial Interaction Framework

#### Map Event Handling

```mermaid
stateDiagram-v2
    [*] --> MapReady
    MapReady --> LayerSelection
    LayerSelection --> FeatureQuery
    FeatureQuery --> PopupDisplay
    PopupDisplay --> AnalysisMode
    AnalysisMode --> SpatialQuery
    SpatialQuery --> ResultsDisplay
    ResultsDisplay --> LayerSelection
    
    AnalysisMode --> DrawingMode
    DrawingMode --> GeometryCreation
    GeometryCreation --> SpatialAnalysis
    SpatialAnalysis --> ResultsDisplay
```

#### Interactive Analysis Tools

```mermaid
classDiagram
    class MapInterface {
        +Leaflet map
        +LayerManager layers
        +ControlManager controls
        +EventManager events
        +initializeMap() void
        +addLayer(layer) void
        +removeLayer(layer) void
        +fitBounds(bounds) void
    }
    
    class SpatialAnalysisTool {
        +String toolType
        +Geometry drawingGeometry
        +AnalysisParams parameters
        +startDrawing() void
        +performAnalysis() Results
        +displayResults() void
    }
    
    class LayerManager {
        +Map~String, Layer~ layers
        +addLayer(name, layer) void
        +removeLayer(name) void
        +toggleLayer(name) void
        +setLayerOpacity(name, opacity) void
    }
    
    MapInterface --> LayerManager
    MapInterface --> SpatialAnalysisTool
```

### Real-time Data Visualization

#### Dynamic Layer Updates

```mermaid
sequenceDiagram
    participant Map as Map Component
    participant WS as WebSocket
    participant API as Backend API
    participant DB as Database
    
    Map->>WS: Subscribe to layer updates
    DB->>API: Data change notification
    API->>WS: Broadcast layer update
    WS->>Map: New feature data
    Map->>Map: Update layer rendering
```

## Dashboard & Admin UI

### Statistics Dashboard Architecture

#### Dashboard Component Structure

```mermaid
graph TD
    A[Dashboard Container] --> B[MetricsOverview]
    A --> C[ChartsSection]
    A --> D[MapSummary]
    A --> E[RecentActivity]
    
    B --> F[TotalAssets]
    B --> G[FRAClaims]
    B --> H[VillagesCovered]
    B --> I[SchemeRecommendations]
    
    C --> J[AssetTypeDistribution]
    C --> K[ConfidenceTrends]
    C --> L[GeographicalDistribution]
    C --> M[TemporalAnalysis]
```

#### Key Performance Indicators

| KPI Category | Metrics | Visualization Type |
|--------------|---------|-------------------|
| Asset Detection | Total Assets, Confidence Distribution | Gauge, Histogram |
| FRA Implementation | Claims Processed, Approval Rate | Progress bars, Pie chart |
| Scheme Convergence | Recommendations Generated, Success Rate | Line chart, Bar chart |
| System Performance | Processing Time, Accuracy Metrics | Time series, Scatter plot |

### User Management System

#### Role-Based Access Control

```mermaid
classDiagram
    class User {
        +UUID id
        +String username
        +String email
        +String password_hash
        +UserRole role
        +DateTime created_at
        +Boolean is_active
    }
    
    class UserRole {
        <<enumeration>>
        SUPER_ADMIN
        ADMIN
        FOREST_OFFICER
        FIELD_OFFICER
        VIEWER
    }
    
    class Permission {
        +String name
        +String description
        +String resource
        +String action
    }
    
    class RolePermission {
        +UserRole role
        +Permission permission
    }
    
    User --> UserRole
    UserRole --> RolePermission
    RolePermission --> Permission
```

#### Admin Interface Components

```mermaid
graph LR
    A[Admin Panel] --> B[User Management]
    A --> C[System Configuration]
    A --> D[Data Management]
    A --> E[Monitoring]
    
    B --> F[User CRUD]
    B --> G[Role Assignment]
    B --> H[Permission Management]
    
    C --> I[AI Model Configuration]
    C --> J[Scheme Parameters]
    C --> K[Map Settings]
    
    D --> L[Data Import/Export]
    D --> M[Backup Management]
    D --> N[Data Validation]
    
    E --> O[System Logs]
    E --> P[Performance Metrics]
    E --> Q[Error Tracking]
```

### System Administration Features

#### Configuration Management

| Configuration Type | Parameters | Update Method |
|-------------------|------------|---------------|
| AI Model Settings | Confidence thresholds, Model versions | Admin UI |
| Map Configuration | Default zoom, Layer visibility | Configuration file |
| Processing Pipeline | Batch sizes, Queue priorities | Environment variables |
| Security Settings | JWT expiration, Rate limits | Secure admin panel |

## Frontend API Integration

### Service Layer Architecture

#### API Client Structure

```mermaid
classDiagram
    class ApiClient {
        +String baseURL
        +AxiosInstance axios
        +AuthInterceptor auth
        +ErrorInterceptor error
        +request(config) Promise
        +get(url, config) Promise
        +post(url, data, config) Promise
        +put(url, data, config) Promise
        +delete(url, config) Promise
    }
    
    class AssetsAPI {
        +getAssets(params) Promise~AssetResponse~
        +getAssetById(id) Promise~Asset~
        +analyzeVillageAssets(villageId) Promise~AnalysisResult~
        +getAssetStatistics(filters) Promise~Statistics~
    }
    
    class DocumentsAPI {
        +uploadDocument(file) Promise~Document~
        +processDocument(id) Promise~ProcessingResult~
        +getDocuments(params) Promise~DocumentResponse~
    }
    
    class SpatialAPI {
        +spatialQuery(geometry, layers) Promise~SpatialResult~
        +getLayerFeatures(layer, bbox) Promise~FeatureCollection~
        +searchFeatures(query) Promise~SearchResult~
    }
    
    ApiClient <|-- AssetsAPI
    ApiClient <|-- DocumentsAPI
    ApiClient <|-- SpatialAPI
```

### State Management with RTK Query

#### Redux Store Configuration

```mermaid
graph TD
    A[Store] --> B[authSlice]
    A --> C[assetsSlice]
    A --> D[documentsSlice]
    A --> E[mapSlice]
    A --> F[uiSlice]
    A --> G[adminSlice]
    
    C --> H[RTK Query API]
    D --> H
    E --> H
    
    H --> I[Caching Layer]
    H --> J[Background Sync]
    H --> K[Optimistic Updates]
```

#### API Slice Definitions

| API Slice | Endpoints | Cache Strategy |
|-----------|-----------|----------------|
| assetsApi | getAssets, analyzeAssets, getStatistics | 5 minute cache |
| documentsApi | uploadDocument, processDocument | No cache |
| spatialApi | spatialQuery, getFeatures | 1 minute cache |
| adminApi | getUsers, updateConfig | Manual invalidation |

### Real-time Communication

#### WebSocket Integration

```mermaid
sequenceDiagram
    participant Client as Frontend
    participant WS as WebSocket Server
    participant Queue as Message Queue
    participant Worker as Background Worker
    
    Client->>WS: Connect with auth token
    WS->>Client: Connection confirmed
    
    Worker->>Queue: Asset analysis complete
    Queue->>WS: Broadcast update
    WS->>Client: Real-time notification
    Client->>Client: Update UI state
```

## Testing Strategy

### Unit Testing Approach

#### Backend Testing Framework

| Component | Testing Framework | Coverage Target |
|-----------|-------------------|-----------------|
| API Endpoints | pytest + FastAPI TestClient | >90% |
| Database Models | pytest-postgresql | >95% |
| AI/ML Models | pytest + mock data | >80% |
| Spatial Operations | pytest + PostGIS | >85% |

#### Frontend Testing Strategy

```mermaid
graph TD
    A[Frontend Testing] --> B[Unit Tests]
    A --> C[Integration Tests]
    A --> D[E2E Tests]
    
    B --> E[Component Tests - Jest/RTL]
    B --> F[Hook Tests - React Testing Library]
    B --> G[Utility Function Tests]
    
    C --> H[API Integration - MSW]
    C --> I[Redux Store Tests]
    C --> J[Map Component Tests]
    
    D --> K[User Workflows - Cypress]
    D --> L[Cross-browser Testing]
    D --> M[Performance Testing]
```

### Integration Testing

#### API Testing Scenarios

| Test Category | Scenarios | Tools |
|---------------|-----------|-------|
| Asset Detection | Upload → Process → Validate results | pytest + mock GEE |
| Spatial Queries | Geometry operations, Performance | PostGIS + pytest |
| Decision Support | Scheme matching, Recommendations | pytest + mock data |
| Authentication | JWT flow, Role permissions | pytest + FastAPI |

## Deployment & DevOps

### Container Architecture

#### Docker Configuration

```mermaid
graph TD
    A[Docker Compose] --> B[Frontend Container]
    A --> C[Backend Container]
    A --> D[Database Container]
    A --> E[Redis Container]
    A --> F[MinIO Container]
    A --> G[Nginx Container]
    
    B --> H[React Build]
    C --> I[FastAPI + Uvicorn]
    D --> J[PostgreSQL + PostGIS]
    
    G --> B
    G --> C
    C --> D
    C --> E
    C --> F
```

#### Kubernetes Deployment

```mermaid
graph TB
    subgraph "Kubernetes Cluster"
        A[Ingress Controller] --> B[Frontend Service]
        A --> C[Backend Service]
        
        B --> D[Frontend Pods]
        C --> E[Backend Pods]
        
        E --> F[Database StatefulSet]
        E --> G[Redis Deployment]
        E --> H[MinIO StatefulSet]
        
        I[ConfigMaps] --> E
        J[Secrets] --> E
        K[PersistentVolumes] --> F
        K --> H
    end
```

### Environment Configuration

#### Environment Variables Schema

| Category | Variables | Description |
|----------|-----------|-------------|
| Database | DATABASE_URL, DB_POOL_SIZE | PostgreSQL connection |
| Redis | REDIS_URL, REDIS_POOL_SIZE | Cache configuration |
| Storage | MINIO_ENDPOINT, MINIO_BUCKET | File storage settings |
| AI/ML | MODEL_PATH, CONFIDENCE_THRESHOLD | ML model configuration |
| External APIs | GEE_SERVICE_ACCOUNT, API_KEYS | Third-party integrations |

### CI/CD Pipeline

#### GitHub Actions Workflow

```mermaid
graph LR
    A[Code Push] --> B[Linting & Testing]
    B --> C[Build Docker Images]
    C --> D[Security Scanning]
    D --> E[Deploy to Staging]
    E --> F[Integration Tests]
    F --> G[Deploy to Production]
    
    B --> H[Backend Tests]
    B --> I[Frontend Tests]
    H --> C
    I --> C
```

#### Deployment Strategies

| Environment | Strategy | Rollback Method |
|-------------|----------|----------------|
| Development | Direct deployment | Git revert |
| Staging | Blue-green deployment | Switch traffic |
| Production | Rolling deployment | Previous version pods |

### Monitoring & Observability

#### Application Monitoring Stack

```mermaid
graph TD
    A[Application] --> B[Prometheus Metrics]
    A --> C[Application Logs]
    A --> D[Error Tracking]
    
    B --> E[Grafana Dashboards]
    C --> F[ELK Stack]
    D --> G[Sentry]
    
    E --> H[Alerting]
    F --> H
    G --> H
    
    H --> I[PagerDuty/Slack]
```

#### Health Check Endpoints

| Service | Endpoint | Check Type |
|---------|----------|------------|
| Backend API | `/health` | Service + DB connectivity |
| Database | `/health/db` | Connection + Query performance |
| Redis | `/health/cache` | Connection + Memory usage |
| AI Models | `/health/models` | Model loading + Inference test |