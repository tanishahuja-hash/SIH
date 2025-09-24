# FRA Atlas & WebGIS Decision Support System - Design Document

## 1. Overview

The FRA Atlas & WebGIS Decision Support System is a comprehensive platform designed to digitize and modernize Forest Rights Act (FRA) management for tribal communities in India. The system combines AI-powered document processing, satellite imagery analysis, and interactive WebGIS capabilities to create a unified decision support platform.

### Core Objectives
- Digitize legacy FRA documents using AI-powered OCR and NER
- Map forest assets using satellite imagery and computer vision
- Provide interactive WebGIS portal for FRA data visualization
- Enable smart convergence of government welfare schemes
- Support decision-making for FRA implementation

### Target Users
- Forest Department Officials
- Tribal Community Members
- Government Administrators
- Policy Makers
- Field Officers

## 2. Technology Stack & Dependencies

### Backend Infrastructure
- **Framework**: FastAPI (Python 3.9+)
- **Database**: PostgreSQL with PostGIS extension
- **Cache**: Redis for session management
- **Message Queue**: Celery with RabbitMQ
- **Storage**: MinIO for document storage
- **Container**: Docker with Kubernetes orchestration
- **Monitoring**: Prometheus + Grafana
- **Logging**: ELK Stack (Elasticsearch, Logstash, Kibana)

### AI/ML Components
- **OCR**: Tesseract 5.0, EasyOCR, TrOCR
- **NLP**: SpaCy with custom FRA entity models
- **Computer Vision**: YOLOv8, U-Net, ResNet-50
- **Satellite Processing**: Google Earth Engine API

### Frontend Stack
- **Framework**: React 18
- **Maps**: Leaflet/OpenLayers
- **Styling**: Material-UI/Tailwind CSS
- **State Management**: Redux/Zustand

### WebGIS Infrastructure
- **Map Server**: GeoServer 2.24
- **Tile Caching**: MapProxy
- **Vector Tiles**: Mapbox Vector Tiles (MVT)
- **Data Format**: Cloud Optimized GeoTIFF (COG)

## 3. Architecture

### System Architecture Overview

```mermaid
graph TB
    subgraph "Frontend Layer"
        A[WebGIS Portal] --> B[React Dashboard]
        B --> C[Mobile Interface]
    end
    
    subgraph "API Gateway"
        D[Authentication Service]
        E[Rate Limiting]
        F[Load Balancer]
    end
    
    subgraph "Microservices"
        G[Document Processing Service]
        H[AI/ML Service]
        I[GIS Service]
        J[Decision Support Service]
        K[Scheme Integration Service]
    end
    
    subgraph "Data Layer"
        L[PostgreSQL + PostGIS]
        M[Redis Cache]
        N[MinIO Storage]
        O[Satellite Data Store]
    end
    
    subgraph "External Services"
        P[Google Earth Engine]
        Q[Government Scheme APIs]
        R[Satellite Data Providers]
    end
    
    A --> D
    B --> E
    C --> F
    
    D --> G
    E --> H
    F --> I
    D --> J
    E --> K
    
    G --> L
    H --> M
    I --> N
    J --> O
    K --> L
    
    H --> P
    K --> Q
    I --> R
```

### Data Pipeline Architecture

```mermaid
flowchart LR
    A[Legacy Documents] --> B[OCR/NER Processing]
    B --> C[Data Validation]
    C --> D[Structured Database]
    
    E[Satellite Imagery] --> F[AI Processing]
    F --> G[Asset Mapping]
    G --> H[Spatial Database]
    
    D --> I[WebGIS Integration]
    H --> I
    I --> J[Decision Support System]
    
    K[Government Schemes API] --> J
    L[Field Data Collection] --> C
```

### Component Architecture

```mermaid
graph TD
    subgraph "Document Processing Module"
        A1[OCR Engine]
        A2[NER Processor]
        A3[Data Validator]
        A4[Confidence Scorer]
    end
    
    subgraph "Asset Mapping Module"
        B1[Satellite Image Preprocessor]
        B2[Object Detection Models]
        B3[Segmentation Models]
        B4[Classification Models]
    end
    
    subgraph "WebGIS Module"
        C1[Map Renderer]
        C2[Layer Manager]
        C3[Spatial Query Engine]
        C4[Visualization Components]
    end
    
    subgraph "Decision Support Module"
        D1[Scheme Matcher]
        D2[Priority Calculator]
        D3[Recommendation Engine]
        D4[Impact Analyzer]
    end
    
    A1 --> A2
    A2 --> A3
    A3 --> A4
    
    B1 --> B2
    B1 --> B3
    B1 --> B4
    
    C1 --> C2
    C2 --> C3
    C3 --> C4
    
    D1 --> D2
    D2 --> D3
    D3 --> D4
```

## 4. API Endpoints Reference

### Document Processing API

| Endpoint | Method | Description | Authentication |
|----------|--------|-------------|----------------|
| `/api/ocr/process` | POST | Process uploaded documents | Bearer Token |
| `/api/ocr/status/{job_id}` | GET | Check processing status | Bearer Token |
| `/api/ocr/results/{job_id}` | GET | Retrieve extraction results | Bearer Token |
| `/api/documents/validate` | POST | Validate extracted data | Bearer Token |

#### Request/Response Schema

```json
// POST /api/ocr/process
{
  "file": "base64_encoded_content",
  "file_type": "pdf|image",
  "language": "hi|en|auto",
  "template": "fra_form|custom"
}

// Response
{
  "job_id": "uuid",
  "status": "processing|completed|failed",
  "confidence_score": 0.95,
  "extracted_data": {
    "holder_name": "string",
    "village": "string",
    "area": "number",
    "coordinates": "geometry"
  }
}
```

### Asset Mapping API

| Endpoint | Method | Description | Authentication |
|----------|--------|-------------|----------------|
| `/api/satellite/analyze` | POST | Analyze satellite imagery | Bearer Token |
| `/api/assets/detect` | POST | Detect assets in region | Bearer Token |
| `/api/assets/village/{id}` | GET | Get village assets | Bearer Token |

### WebGIS API

| Endpoint | Method | Description | Authentication |
|----------|--------|-------------|----------------|
| `/api/gis/layers` | GET | Get available map layers | Public |
| `/api/gis/tiles/{z}/{x}/{y}` | GET | Serve map tiles | Public |
| `/api/gis/query/spatial` | POST | Spatial query operations | Bearer Token |
| `/api/gis/features/{layer}` | GET | Get layer features | Bearer Token |

### Decision Support API

| Endpoint | Method | Description | Authentication |
|----------|--------|-------------|----------------|
| `/api/dss/recommend` | POST | Get scheme recommendations | Bearer Token |
| `/api/dss/priority` | GET | Calculate implementation priority | Bearer Token |
| `/api/fra/status` | GET | FRA claim status tracking | Bearer Token |

## 5. Data Models & ORM Mapping

### Core Data Models

```python
# FRA Claims Model
class FRAClaim(models.Model):
    id = models.UUIDField(primary_key=True)
    holder_name = models.CharField(max_length=255)
    village = models.ForeignKey('Village', on_delete=models.CASCADE)
    claim_type = models.CharField(choices=[('IFR', 'Individual'), ('CFR', 'Community')])
    area_hectares = models.DecimalField(max_digits=10, decimal_places=4)
    status = models.CharField(choices=[('PENDING', 'Pending'), ('APPROVED', 'Approved'), ('REJECTED', 'Rejected')])
    geometry = models.GeometryField(srid=4326)
    submission_date = models.DateTimeField()
    
# Asset Detection Model
class DetectedAsset(models.Model):
    id = models.UUIDField(primary_key=True)
    asset_type = models.CharField(choices=[('AGRICULTURE', 'Agricultural Land'), ('FOREST', 'Forest Cover')])
    village = models.ForeignKey('Village', on_delete=models.CASCADE)
    detection_date = models.DateTimeField()
    confidence_score = models.FloatField()
    geometry = models.GeometryField(srid=4326)
    satellite_source = models.CharField(max_length=50)

# Scheme Integration Model
class SchemeEligibility(models.Model):
    fra_claim = models.ForeignKey(FRAClaim, on_delete=models.CASCADE)
    scheme = models.ForeignKey('GovernmentScheme', on_delete=models.CASCADE)
    eligibility_score = models.FloatField()
    recommendation_date = models.DateTimeField()
    status = models.CharField(choices=[('RECOMMENDED', 'Recommended'), ('APPLIED', 'Applied')])
```

### Database Relationships

```mermaid
erDiagram
    FRAClaim ||--o{ SchemeEligibility : has
    Village ||--o{ FRAClaim : contains
    Village ||--o{ DetectedAsset : contains
    GovernmentScheme ||--o{ SchemeEligibility : applies_to
    
    FRAClaim {
        uuid id PK
        string holder_name
        uuid village_id FK
        string claim_type
        decimal area_hectares
        string status
        geometry geometry
        datetime submission_date
    }
    
    DetectedAsset {
        uuid id PK
        string asset_type
        uuid village_id FK
        datetime detection_date
        float confidence_score
        geometry geometry
        string satellite_source
    }
    
    SchemeEligibility {
        uuid fra_claim_id FK
        uuid scheme_id FK
        float eligibility_score
        datetime recommendation_date
        string status
    }
```

## 6. Business Logic Layer

### Document Processing Architecture

```mermaid
flowchart TD
    A[Document Upload] --> B{File Type Check}
    B -->|PDF| C[PDF to Image Conversion]
    B -->|Image| D[Image Preprocessing]
    C --> D
    D --> E[OCR Processing]
    E --> F[Multi-stage Validation]
    F --> G{Confidence Check}
    G -->|High| H[Auto-approve]
    G -->|Low| I[Manual Review Queue]
    H --> J[Database Storage]
    I --> K[Human Verification]
    K --> J
```

### Asset Detection Processing

```mermaid
flowchart TD
    A[Satellite Image] --> B[Preprocessing Pipeline]
    B --> C[Tile Generation]
    C --> D[Model Inference]
    D --> E[Post-processing]
    E --> F[Confidence Filtering]
    F --> G[Spatial Validation]
    G --> H[Asset Classification]
    H --> I[Database Storage]
```

### Scheme Convergence Logic

```mermaid
flowchart TD
    A[FRA Holder Profile] --> B[Extract Characteristics]
    B --> C[Land Type Analysis]
    B --> D[Water Access Assessment]
    B --> E[Infrastructure Gap Analysis]
    C --> F[Scheme Matching Engine]
    D --> F
    E --> F
    F --> G[Priority Scoring]
    G --> H[Recommendation Generation]
```

## 7. Middleware & Interceptors

### Authentication Middleware
- JWT token validation
- Role-based access control
- Session management

### Logging Middleware
- Request/response logging
- Performance metrics
- Error tracking

### Rate Limiting
- API endpoint throttling
- User-based rate limits
- Abuse prevention

### CORS Configuration
- Cross-origin request handling
- Secure header management

## 8. Testing Strategy

### Unit Testing Framework
- **Backend**: pytest with coverage reporting
- **Frontend**: Jest + React Testing Library
- **AI Models**: Model validation tests

### Testing Categories

#### Backend API Testing
```python
def test_ocr_processing():
    """Test document OCR processing pipeline"""
    response = client.post('/api/ocr/process', {
        'file': sample_document,
        'language': 'hi'
    })
    assert response.status_code == 200
    assert response.json()['confidence_score'] > 0.8

def test_spatial_query():
    """Test WebGIS spatial query functionality"""
    query = {
        'geometry': test_polygon,
        'layer': 'fra_claims'
    }
    response = client.post('/api/gis/query/spatial', query)
    assert len(response.json()['features']) > 0
```

#### Frontend Component Testing
```javascript
describe('MapComponent', () => {
  test('renders map with FRA layers', () => {
    render(<MapComponent layers={['fra_claims', 'assets']} />);
    expect(screen.getByTestId('map-container')).toBeInTheDocument();
  });

  test('handles layer toggle', () => {
    const { getByText } = render(<LayerControl />);
    fireEvent.click(getByText('FRA Claims'));
    expect(mockToggleLayer).toHaveBeenCalledWith('fra_claims');
  });
});
```

#### AI Model Testing
```python
def test_asset_detection_accuracy():
    """Test satellite image asset detection model"""
    test_images = load_test_dataset()
    predictions = asset_model.predict(test_images)
    accuracy = calculate_accuracy(predictions, ground_truth)
    assert accuracy > 0.85

def test_ocr_extraction():
    """Test OCR extraction accuracy on FRA documents"""
    test_docs = load_fra_test_documents()
    results = ocr_pipeline.process(test_docs)
    assert results['entity_accuracy'] > 0.9
```

### Performance Testing
- Load testing for concurrent users
- API response time benchmarks
- Map tile serving performance
- Database query optimization

### Integration Testing
- End-to-end workflow testing
- Third-party API integration
- Cross-browser compatibility
- Mobile responsiveness

### Test Data Management
- Synthetic FRA document generation
- Satellite image test datasets
- Mock government scheme APIs
- Geospatial test data creation

## 9. Frontend Architecture

### Component Hierarchy

```mermaid
graph TD
    A[App Root] --> B[Authentication Provider]
    B --> C[Router]
    C --> D[Dashboard Layout]
    C --> E[Map Layout]
    C --> F[Admin Layout]
    
    D --> G[Sidebar Navigation]
    D --> H[Main Content]
    H --> I[Statistics Cards]
    H --> J[Charts Dashboard]
    H --> K[Recent Activity]
    
    E --> L[Map Container]
    E --> M[Layer Control]
    E --> N[Search Panel]
    L --> O[Leaflet Map]
    L --> P[Custom Markers]
    L --> Q[Drawing Tools]
    
    F --> R[User Management]
    F --> S[System Settings]
    F --> T[Data Import]
```

### State Management Architecture

```mermaid
graph LR
    A[Redux Store] --> B[Auth Slice]
    A --> C[Map Slice]
    A --> D[Documents Slice]
    A --> E[Assets Slice]
    A --> F[UI Slice]
    
    B --> G[User State]
    B --> H[Permissions]
    
    C --> I[Active Layers]
    C --> J[Map Bounds]
    C --> K[Selected Features]
    
    D --> L[Upload Progress]
    D --> M[Processing Status]
    D --> N[Extracted Data]
    
    E --> O[Asset List]
    E --> P[Detection Results]
    E --> Q[Confidence Scores]
```

### Props/State Management

| Component | Props | State | Hooks Used |
|-----------|-------|-------|------------|
| MapContainer | `layers`, `bounds`, `onFeatureSelect` | `zoom`, `center`, `selectedFeature` | `useMap`, `useSelector` |
| DocumentUpload | `onUpload`, `acceptedTypes` | `files`, `progress`, `status` | `useState`, `useCallback` |
| LayerControl | `availableLayers`, `activeLayers` | `collapsed`, `filters` | `useReducer`, `useEffect` |
| AssetViewer | `assets`, `village` | `selectedAsset`, `viewMode` | `useMemo`, `useAssets` |

### Routing & Navigation

```typescript
const routeConfig = {
  '/': 'Dashboard',
  '/map': 'Interactive Map',
  '/documents': 'Document Management',
  '/assets': 'Asset Viewer',
  '/schemes': 'Scheme Convergence',
  '/reports': 'Analytics & Reports',
  '/admin': 'Administration'
};

// Protected routes with role-based access
const protectedRoutes = {
  '/admin': ['ADMIN'],
  '/documents/upload': ['ADMIN', 'OPERATOR'],
  '/schemes/manage': ['ADMIN', 'SCHEME_MANAGER']
};
```

### Styling Strategy

- **CSS Framework**: Tailwind CSS with custom design tokens
- **Component Library**: Headless UI for accessibility
- **Icons**: Heroicons with custom FRA-specific icons
- **Theme**: Dark/Light mode support
- **Responsive**: Mobile-first design approach

### API Integration Layer

```typescript
// API Client Configuration
class APIClient {
  constructor(baseURL: string) {
    this.client = axios.create({
      baseURL,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json'
      }
    });
    
    this.setupInterceptors();
  }
  
  // Request/Response interceptors
  private setupInterceptors() {
    this.client.interceptors.request.use(
      (config) => this.addAuthToken(config),
      (error) => Promise.reject(error)
    );
    
    this.client.interceptors.response.use(
      (response) => response,
      (error) => this.handleError(error)
    );
  }
}

// Service Layer
class DocumentService {
  async uploadDocument(file: File, metadata: DocumentMetadata) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('metadata', JSON.stringify(metadata));
    
    return this.apiClient.post('/api/documents/upload', formData);
  }
  
  async getProcessingStatus(jobId: string) {
    return this.apiClient.get(`/api/documents/status/${jobId}`);
  }
}
```

## 10. WebGIS Architecture

### Map Layers Configuration

| Layer Name | Type | Source | Refresh Rate | Permissions |
|------------|------|--------|--------------|-------------|
| Base Map | Raster | OpenStreetMap | Static | Public |
| Administrative | Vector | Government API | Monthly | Public |
| FRA Claims | Vector | Internal DB | Real-time | Authenticated |
| Forest Cover | Raster | Satellite | Weekly | Public |
| Detected Assets | Vector | AI Pipeline | Daily | Authenticated |
| Villages | Vector | Census Data | Yearly | Public |

### Spatial Query Engine

```mermaid
flowchart TD
    A[User Query] --> B{Query Type}
    B -->|Point| C[Point-in-Polygon]
    B -->|Buffer| D[Spatial Buffer]
    B -->|Intersection| E[Geometry Intersection]
    B -->|Proximity| F[Distance Analysis]
    
    C --> G[PostGIS Query]
    D --> G
    E --> G
    F --> G
    
    G --> H[Result Processing]
    H --> I[GeoJSON Response]
```

### Visualization Components

```typescript
// Custom Map Controls
interface MapControlProps {
  position: 'topleft' | 'topright' | 'bottomleft' | 'bottomright';
  children: React.ReactNode;
}

// Layer Toggle Component
interface LayerToggleProps {
  layer: MapLayer;
  isActive: boolean;
  onToggle: (layerId: string) => void;
  permissions: string[];
}

// Feature Info Panel
interface FeatureInfoProps {
  feature: GeoJSONFeature;
  onEdit?: (feature: GeoJSONFeature) => void;
  onDelete?: (featureId: string) => void;
}
```

## 11. AI/ML Model Architecture

### OCR Pipeline Configuration

```mermaid
flowchart TD
    A[Input Document] --> B[Image Preprocessing]
    B --> C[Language Detection]
    C --> D{Language}
    D -->|Hindi| E[Tesseract Hindi Model]
    D -->|English| F[Tesseract English Model]
    D -->|Mixed| G[EasyOCR Multi-language]
    
    E --> H[Text Post-processing]
    F --> H
    G --> H
    
    H --> I[NER Processing]
    I --> J[Entity Validation]
    J --> K[Confidence Scoring]
```

### Computer Vision Models

| Model Type | Architecture | Input Size | Output | Accuracy Target |
|------------|--------------|------------|--------|------------------|
| Land Classification | ResNet-50 | 224x224 | 8 classes | 92% |
| Water Detection | U-Net | 256x256 | Binary mask | 94% |
| Settlement Detection | YOLOv8 | 640x640 | Bounding boxes | 88% |
| Road Extraction | U-Net | 512x512 | Binary mask | 85% |

### Model Training Pipeline

```python
# Training Configuration
class ModelConfig:
    def __init__(self):
        self.batch_size = 32
        self.learning_rate = 0.001
        self.epochs = 100
        self.validation_split = 0.2
        self.early_stopping_patience = 10
        
# Data Augmentation
augmentation_pipeline = [
    RandomRotation(degrees=15),
    RandomBrightness(factor=0.2),
    RandomContrast(factor=0.2),
    RandomNoise(stddev=0.1)
]

# Model Evaluation
def evaluate_model(model, test_data):
    metrics = {
        'accuracy': calculate_accuracy(model, test_data),
        'precision': calculate_precision(model, test_data),
        'recall': calculate_recall(model, test_data),
        'f1_score': calculate_f1_score(model, test_data)
    }
    return metrics
```

## 12. Security Architecture

### Authentication Flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant A as Auth Service
    participant D as Database
    
    U->>F: Login Request
    F->>A: Credentials
    A->>D: Validate User
    D-->>A: User Data
    A->>A: Generate JWT
    A-->>F: JWT Token
    F-->>U: Authenticated Session
    
    U->>F: Protected Request
    F->>A: Validate Token
    A-->>F: Token Valid
    F->>+Backend: API Request
    Backend-->>-F: Response
    F-->>U: Data
```

### Role-Based Access Control

| Role | Permissions | Access Level |
|------|-------------|---------------|
| Super Admin | All operations | System-wide |
| State Admin | State-level data | State boundaries |
| District Officer | District data | District boundaries |
| Block Officer | Block data | Block boundaries |
| Village Officer | Village data | Village boundaries |
| Public User | Read-only access | Public data only |

### Data Protection Measures

- **Encryption**: AES-256 for data at rest
- **Transport**: TLS 1.3 for data in transit
- **API Security**: Rate limiting, input validation
- **Database**: Row-level security policies
- **Audit**: Comprehensive activity logging
- **Privacy**: PII anonymization for analytics

## 13. Performance Optimization

### Caching Strategy

```mermaid
graph LR
    A[User Request] --> B{Cache Check}
    B -->|Hit| C[Return Cached Data]
    B -->|Miss| D[Query Database]
    D --> E[Store in Cache]
    E --> F[Return Data]
    
    G[Redis Cache] --> H[API Responses]
    G --> I[Map Tiles]
    G --> J[Processed Documents]
    G --> K[Asset Detection Results]
```

### Database Optimization

```sql
-- Spatial Indexing
CREATE INDEX idx_fra_claims_geom ON fra_claims USING GIST (geometry);
CREATE INDEX idx_villages_geom ON villages USING GIST (geometry);
CREATE INDEX idx_assets_geom ON detected_assets USING GIST (geometry);

-- Query Optimization
CREATE INDEX idx_fra_claims_status ON fra_claims (status);
CREATE INDEX idx_claims_village_date ON fra_claims (village_id, submission_date);
CREATE INDEX idx_assets_type_confidence ON detected_assets (asset_type, confidence_score);
```

### Frontend Performance

- **Code Splitting**: Route-based lazy loading
- **Image Optimization**: WebP format with fallbacks
- **Bundle Analysis**: Webpack bundle analyzer
- **Memoization**: React.memo for expensive components
- **Virtual Scrolling**: For large data lists
- **Service Workers**: Offline capability and caching