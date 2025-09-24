# Design Document

## Overview

This design document outlines the technical approach for implementing the remaining features of the FRA Atlas & WebGIS Decision Support System. Building upon the existing foundation (project infrastructure, backend core, database models, authentication, document processing, WebGIS backend, frontend setup, and testing), this design focuses on five key modules: Asset Mapping with computer vision, Decision Support System with intelligent recommendations, Interactive Map Interface with Leaflet integration, Dashboard & Admin UI, and Frontend API Integration with robust state management.

The design emphasizes modularity, scalability, and maintainability while leveraging the existing FastAPI backend, PostgreSQL+PostGIS database, React frontend, and established authentication system.

## Architecture

### High-Level System Architecture

```mermaid
graph TB
    subgraph "Frontend Layer (React + Leaflet)"
        A[Interactive Map Interface]
        B[Dashboard & Admin UI]
        C[API Integration Layer]
    end
    
    subgraph "Backend Services (FastAPI)"
        D[Asset Mapping Service]
        E[Decision Support Service]
        F[Existing WebGIS APIs]
        G[Existing Auth Service]
    end
    
    subgraph "AI/ML Pipeline"
        H[Computer Vision Models]
        I[Recommendation Engine]
        J[Satellite Image Processor]
    end
    
    subgraph "Data Layer"
        K[PostgreSQL + PostGIS]
        L[Redis Cache]
        M[MinIO Storage]
    end
    
    A --> C
    B --> C
    C --> D
    C --> E
    C --> F
    D --> H
    D --> J
    E --> I
    H --> K
    I --> K
    D --> L
    E --> L
    J --> M
```

### Module Integration Architecture

```mermaid
graph LR
    subgraph "Asset Mapping Module"
        A1[Satellite Image Preprocessor]
        A2[YOLOv8 Object Detection]
        A3[U-Net Segmentation]
        A4[ResNet-50 Classification]
        A5[Asset Database Writer]
    end
    
    subgraph "Decision Support Module"
        B1[Profile Analyzer]
        B2[Scheme Matcher]
        B3[ML Recommendation Engine]
        B4[Priority Calculator]
    end
    
    subgraph "Map Interface Module"
        C1[Leaflet Map Controller]
        C2[Layer Manager]
        C3[Spatial Interaction Handler]
        C4[Feature Popup Manager]
    end
    
    subgraph "Dashboard Module"
        D1[Statistics Aggregator]
        D2[User Management Interface]
        D3[System Monitor]
        D4[Report Generator]
    end
    
    A1 --> A2
    A2 --> A3
    A3 --> A4
    A4 --> A5
    
    B1 --> B2
    B2 --> B3
    B3 --> B4
    
    C1 --> C2
    C2 --> C3
    C3 --> C4
    
    D1 --> D2
    D2 --> D3
    D3 --> D4
```

## Components and Interfaces

### 1. Asset Mapping Module

#### Computer Vision Pipeline
```python
class AssetMappingService:
    def __init__(self):
        self.yolo_model = YOLOv8Model('assets/yolov8_fra.pt')
        self.unet_model = UNetModel('assets/unet_segmentation.pt')
        self.resnet_model = ResNetClassifier('assets/resnet50_landuse.pt')
        self.preprocessor = SatelliteImagePreprocessor()
    
    async def process_satellite_image(self, image_data: bytes, coordinates: Tuple[float, float]) -> AssetDetectionResult:
        # Preprocess satellite imagery
        processed_tiles = await self.preprocessor.create_tiles(image_data, tile_size=512)
        
        # Run computer vision models
        detections = await self.detect_objects(processed_tiles)
        segmentation = await self.segment_land_use(processed_tiles)
        classification = await self.classify_terrain(processed_tiles)
        
        # Combine results and calculate confidence scores
        combined_results = self.combine_model_outputs(detections, segmentation, classification)
        
        return AssetDetectionResult(
            assets=combined_results,
            confidence_scores=self.calculate_confidence(combined_results),
            processing_metadata=self.get_processing_metadata()
        )
```

#### Asset Detection Models Configuration
```python
@dataclass
class ModelConfig:
    yolo_config = {
        'model_path': 'assets/yolov8_fra.pt',
        'confidence_threshold': 0.7,
        'iou_threshold': 0.5,
        'classes': ['agriculture', 'settlement', 'water_body', 'road']
    }
    
    unet_config = {
        'model_path': 'assets/unet_segmentation.pt',
        'input_size': (256, 256),
        'classes': ['forest', 'agriculture', 'water', 'urban', 'barren']
    }
    
    resnet_config = {
        'model_path': 'assets/resnet50_landuse.pt',
        'input_size': (224, 224),
        'classes': 8  # Number of land use classes
    }
```

#### API Endpoints
```python
@router.post("/api/assets/analyze")
async def analyze_satellite_image(
    image_data: UploadFile,
    coordinates: CoordinateModel,
    current_user: User = Depends(get_current_user)
) -> AssetAnalysisResponse:
    """Analyze satellite imagery for asset detection"""
    
@router.get("/api/assets/village/{village_id}")
async def get_village_assets(
    village_id: UUID,
    asset_type: Optional[str] = None,
    confidence_threshold: float = 0.8
) -> List[DetectedAsset]:
    """Retrieve detected assets for a specific village"""
```

### 2. Decision Support System

#### Recommendation Engine Architecture
```python
class DecisionSupportService:
    def __init__(self):
        self.scheme_matcher = SchemeMatcher()
        self.ml_recommender = MLRecommendationEngine()
        self.priority_calculator = PriorityCalculator()
    
    async def generate_recommendations(self, fra_holder_id: UUID) -> SchemeRecommendations:
        # Analyze FRA holder profile
        profile = await self.analyze_holder_profile(fra_holder_id)
        
        # Match against available schemes
        eligible_schemes = await self.scheme_matcher.find_eligible_schemes(profile)
        
        # Apply ML-based ranking
        ranked_schemes = await self.ml_recommender.rank_schemes(profile, eligible_schemes)
        
        # Calculate implementation priority
        priorities = await self.priority_calculator.calculate_priorities(ranked_schemes)
        
        return SchemeRecommendations(
            holder_id=fra_holder_id,
            recommendations=ranked_schemes,
            priorities=priorities,
            generated_at=datetime.utcnow()
        )
```

#### Machine Learning Recommendation Model
```python
class MLRecommendationEngine:
    def __init__(self):
        self.model = joblib.load('models/scheme_recommendation_model.pkl')
        self.feature_encoder = joblib.load('models/feature_encoder.pkl')
    
    async def rank_schemes(self, profile: HolderProfile, schemes: List[Scheme]) -> List[RankedScheme]:
        # Extract features from profile and schemes
        features = self.extract_features(profile, schemes)
        
        # Encode categorical features
        encoded_features = self.feature_encoder.transform(features)
        
        # Predict relevance scores
        relevance_scores = self.model.predict_proba(encoded_features)
        
        # Rank schemes by relevance
        ranked_schemes = self.rank_by_relevance(schemes, relevance_scores)
        
        return ranked_schemes
```

#### API Endpoints
```python
@router.post("/api/dss/recommend")
async def get_scheme_recommendations(
    holder_id: UUID,
    filters: Optional[RecommendationFilters] = None
) -> SchemeRecommendations:
    """Generate scheme recommendations for FRA holder"""

@router.get("/api/dss/schemes/{scheme_id}/eligibility")
async def check_scheme_eligibility(
    scheme_id: UUID,
    holder_id: UUID
) -> EligibilityResult:
    """Check eligibility for specific scheme"""
```

### 3. Interactive Map Interface

#### Leaflet Integration Architecture
```typescript
interface MapComponentProps {
  initialCenter: [number, number];
  initialZoom: number;
  layers: MapLayer[];
  onFeatureSelect: (feature: GeoJSONFeature) => void;
  onBoundsChange: (bounds: LatLngBounds) => void;
}

class MapController {
  private map: L.Map;
  private layerManager: LayerManager;
  private interactionHandler: SpatialInteractionHandler;
  
  constructor(containerId: string, options: MapOptions) {
    this.initializeMap(containerId, options);
    this.setupEventHandlers();
  }
  
  private initializeMap(containerId: string, options: MapOptions): void {
    this.map = L.map(containerId, {
      center: options.center,
      zoom: options.zoom,
      zoomControl: true,
      attributionControl: true
    });
    
    // Add base layers
    this.addBaseLayers();
    
    // Initialize layer manager
    this.layerManager = new LayerManager(this.map);
    
    // Initialize interaction handler
    this.interactionHandler = new SpatialInteractionHandler(this.map);
  }
}
```

#### Layer Management System
```typescript
class LayerManager {
  private activeLayers: Map<string, L.Layer> = new Map();
  private layerConfigs: Map<string, LayerConfig> = new Map();
  
  async addLayer(layerId: string, config: LayerConfig): Promise<void> {
    const layer = await this.createLayer(config);
    this.activeLayers.set(layerId, layer);
    this.map.addLayer(layer);
    
    // Setup layer-specific event handlers
    this.setupLayerEvents(layer, config);
  }
  
  private async createLayer(config: LayerConfig): Promise<L.Layer> {
    switch (config.type) {
      case 'vector':
        return this.createVectorLayer(config);
      case 'raster':
        return this.createRasterLayer(config);
      case 'tile':
        return this.createTileLayer(config);
      default:
        throw new Error(`Unsupported layer type: ${config.type}`);
    }
  }
}
```

#### Spatial Interaction Handler
```typescript
class SpatialInteractionHandler {
  private drawingTools: L.Control.Draw;
  private editableLayers: L.FeatureGroup;
  
  constructor(private map: L.Map) {
    this.setupDrawingTools();
    this.setupEventHandlers();
  }
  
  private setupDrawingTools(): void {
    this.editableLayers = new L.FeatureGroup();
    this.map.addLayer(this.editableLayers);
    
    this.drawingTools = new L.Control.Draw({
      edit: {
        featureGroup: this.editableLayers,
        remove: true
      },
      draw: {
        polygon: true,
        rectangle: true,
        circle: true,
        marker: true,
        polyline: true
      }
    });
    
    this.map.addControl(this.drawingTools);
  }
}
```

### 4. Dashboard & Admin UI

#### Statistics Dashboard Architecture
```typescript
interface DashboardProps {
  timeRange: TimeRange;
  filters: DashboardFilters;
  refreshInterval: number;
}

class StatisticsAggregator {
  async getSystemMetrics(timeRange: TimeRange): Promise<SystemMetrics> {
    const [
      processingStats,
      userActivity,
      systemHealth,
      dataQuality
    ] = await Promise.all([
      this.getProcessingStatistics(timeRange),
      this.getUserActivityMetrics(timeRange),
      this.getSystemHealthMetrics(),
      this.getDataQualityMetrics(timeRange)
    ]);
    
    return {
      processing: processingStats,
      userActivity,
      systemHealth,
      dataQuality,
      generatedAt: new Date()
    };
  }
}
```

#### User Management Interface
```typescript
interface UserManagementProps {
  users: User[];
  roles: Role[];
  permissions: Permission[];
  onUserUpdate: (user: User) => void;
  onRoleAssign: (userId: string, roleId: string) => void;
}

class UserManagementService {
  async createUser(userData: CreateUserRequest): Promise<User> {
    // Validate user data
    await this.validateUserData(userData);
    
    // Create user with role assignment
    const user = await this.userRepository.create(userData);
    
    // Assign geographical boundaries
    await this.assignGeographicalBoundaries(user.id, userData.jurisdiction);
    
    // Send welcome email
    await this.notificationService.sendWelcomeEmail(user);
    
    return user;
  }
}
```

#### System Monitoring Dashboard
```typescript
class SystemMonitor {
  private metricsCollector: MetricsCollector;
  private alertManager: AlertManager;
  
  async getSystemHealth(): Promise<SystemHealthStatus> {
    const metrics = await this.metricsCollector.collect();
    
    return {
      cpu: metrics.cpu,
      memory: metrics.memory,
      disk: metrics.disk,
      database: await this.checkDatabaseHealth(),
      redis: await this.checkRedisHealth(),
      services: await this.checkServiceHealth(),
      alerts: await this.alertManager.getActiveAlerts()
    };
  }
}
```

### 5. Frontend API Integration

#### Service Layer Architecture
```typescript
class APIService {
  private client: AxiosInstance;
  private authService: AuthService;
  private cacheManager: CacheManager;
  
  constructor() {
    this.client = axios.create({
      baseURL: process.env.REACT_APP_API_BASE_URL,
      timeout: 30000
    });
    
    this.setupInterceptors();
  }
  
  private setupInterceptors(): void {
    // Request interceptor for authentication
    this.client.interceptors.request.use(
      (config) => this.addAuthToken(config),
      (error) => Promise.reject(error)
    );
    
    // Response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => this.handleResponse(response),
      (error) => this.handleError(error)
    );
  }
}
```

#### State Management with Redux Toolkit
```typescript
// Asset Mapping Slice
const assetMappingSlice = createSlice({
  name: 'assetMapping',
  initialState: {
    detectedAssets: [],
    processingStatus: 'idle',
    selectedAsset: null,
    filters: defaultFilters
  },
  reducers: {
    setProcessingStatus: (state, action) => {
      state.processingStatus = action.payload;
    },
    addDetectedAssets: (state, action) => {
      state.detectedAssets.push(...action.payload);
    },
    selectAsset: (state, action) => {
      state.selectedAsset = action.payload;
    }
  },
  extraReducers: (builder) => {
    builder
      .addCase(analyzeImage.pending, (state) => {
        state.processingStatus = 'processing';
      })
      .addCase(analyzeImage.fulfilled, (state, action) => {
        state.processingStatus = 'completed';
        state.detectedAssets = action.payload;
      });
  }
});

// Decision Support Slice
const decisionSupportSlice = createSlice({
  name: 'decisionSupport',
  initialState: {
    recommendations: [],
    schemes: [],
    selectedRecommendation: null,
    loading: false
  },
  reducers: {
    setRecommendations: (state, action) => {
      state.recommendations = action.payload;
    },
    selectRecommendation: (state, action) => {
      state.selectedRecommendation = action.payload;
    }
  }
});
```

#### Offline Capability and Sync
```typescript
class OfflineManager {
  private db: IDBDatabase;
  private syncQueue: SyncOperation[] = [];
  
  async initialize(): Promise<void> {
    this.db = await this.openDatabase();
    this.setupSyncWorker();
    this.monitorConnectivity();
  }
  
  async queueOperation(operation: SyncOperation): Promise<void> {
    // Store operation in IndexedDB
    await this.storeOperation(operation);
    
    // Add to sync queue
    this.syncQueue.push(operation);
    
    // Attempt immediate sync if online
    if (navigator.onLine) {
      await this.processSyncQueue();
    }
  }
  
  private async processSyncQueue(): Promise<void> {
    while (this.syncQueue.length > 0 && navigator.onLine) {
      const operation = this.syncQueue.shift();
      try {
        await this.executeOperation(operation);
        await this.removeStoredOperation(operation.id);
      } catch (error) {
        // Re-queue operation for retry
        this.syncQueue.unshift(operation);
        break;
      }
    }
  }
}
```

## Data Models

### Asset Detection Models
```python
class DetectedAsset(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    asset_type: AssetType
    village_id: UUID
    geometry: Any  # PostGIS geometry
    confidence_score: float = Field(ge=0.0, le=1.0)
    detection_date: datetime
    satellite_source: str
    model_version: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        orm_mode = True

class AssetDetectionResult(BaseModel):
    job_id: UUID
    assets: List[DetectedAsset]
    processing_metadata: ProcessingMetadata
    confidence_summary: ConfidenceSummary
```

### Decision Support Models
```python
class SchemeRecommendation(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    fra_holder_id: UUID
    scheme_id: UUID
    relevance_score: float = Field(ge=0.0, le=1.0)
    priority_level: PriorityLevel
    recommendation_date: datetime
    status: RecommendationStatus
    implementation_timeline: Optional[str]
    expected_benefits: Dict[str, Any]
    
class HolderProfile(BaseModel):
    holder_id: UUID
    demographics: Demographics
    land_characteristics: LandCharacteristics
    socioeconomic_indicators: SocioeconomicIndicators
    scheme_history: List[SchemeApplication]
```

### Frontend State Models
```typescript
interface MapState {
  center: [number, number];
  zoom: number;
  bounds: LatLngBounds | null;
  activeLayers: string[];
  selectedFeatures: GeoJSONFeature[];
  drawingMode: DrawingMode;
  spatialQuery: SpatialQuery | null;
}

interface DashboardState {
  metrics: SystemMetrics | null;
  timeRange: TimeRange;
  filters: DashboardFilters;
  loading: boolean;
  error: string | null;
  refreshInterval: number;
}
```

## Error Handling

### Backend Error Handling
```python
class AssetMappingException(Exception):
    """Base exception for asset mapping operations"""
    pass

class ModelInferenceError(AssetMappingException):
    """Raised when ML model inference fails"""
    pass

class ImageProcessingError(AssetMappingException):
    """Raised when image preprocessing fails"""
    pass

@app.exception_handler(AssetMappingException)
async def asset_mapping_exception_handler(request: Request, exc: AssetMappingException):
    return JSONResponse(
        status_code=422,
        content={
            "error": "Asset mapping error",
            "detail": str(exc),
            "type": exc.__class__.__name__
        }
    )
```

### Frontend Error Handling
```typescript
class ErrorBoundary extends React.Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  
  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }
  
  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    // Log error to monitoring service
    this.logErrorToService(error, errorInfo);
  }
  
  render() {
    if (this.state.hasError) {
      return <ErrorFallback error={this.state.error} />;
    }
    
    return this.props.children;
  }
}
```

## Testing Strategy

### Backend Testing
```python
# Asset Mapping Tests
@pytest.mark.asyncio
async def test_satellite_image_analysis():
    """Test satellite image analysis pipeline"""
    service = AssetMappingService()
    test_image = load_test_satellite_image()
    
    result = await service.process_satellite_image(test_image, (12.34, 56.78))
    
    assert len(result.assets) > 0
    assert all(asset.confidence_score >= 0.7 for asset in result.assets)
    assert result.processing_metadata.model_versions is not None

# Decision Support Tests
@pytest.mark.asyncio
async def test_scheme_recommendations():
    """Test scheme recommendation generation"""
    service = DecisionSupportService()
    test_holder_id = uuid4()
    
    recommendations = await service.generate_recommendations(test_holder_id)
    
    assert len(recommendations.recommendations) > 0
    assert all(rec.relevance_score >= 0.5 for rec in recommendations.recommendations)
```

### Frontend Testing
```typescript
// Map Component Tests
describe('InteractiveMap', () => {
  test('renders map with correct initial state', () => {
    const props = {
      initialCenter: [20.5937, 78.9629],
      initialZoom: 5,
      layers: mockLayers
    };
    
    render(<InteractiveMap {...props} />);
    
    expect(screen.getByTestId('map-container')).toBeInTheDocument();
  });
  
  test('handles layer toggle correctly', async () => {
    const onLayerToggle = jest.fn();
    render(<LayerControl layers={mockLayers} onToggle={onLayerToggle} />);
    
    fireEvent.click(screen.getByText('FRA Claims'));
    
    expect(onLayerToggle).toHaveBeenCalledWith('fra_claims', true);
  });
});

// Dashboard Tests
describe('Dashboard', () => {
  test('displays system metrics correctly', async () => {
    const mockMetrics = createMockMetrics();
    jest.spyOn(api, 'getSystemMetrics').mockResolvedValue(mockMetrics);
    
    render(<Dashboard />);
    
    await waitFor(() => {
      expect(screen.getByText('Processing Statistics')).toBeInTheDocument();
      expect(screen.getByText('User Activity')).toBeInTheDocument();
    });
  });
});
```

This design provides a comprehensive technical foundation for implementing the remaining features while building on the existing system architecture. The modular approach ensures maintainability and scalability as the system grows.