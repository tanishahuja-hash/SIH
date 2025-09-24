import apiClient from './apiClient';

export interface DetectedAsset {
  id: string;
  assetType: 'AGRICULTURE' | 'FOREST' | 'WATER_BODY' | 'SETTLEMENT' | 'INFRASTRUCTURE';
  villageId: string;
  villageName?: string;
  confidenceScore: number;
  areaHectares: number;
  areaAcres: number;
  detectionDate: string;
  imageDate?: string;
  satelliteSource?: string;
  metadata?: Record<string, any>;
  geometry?: any;
}

export interface AssetListResponse {
  assets: DetectedAsset[];
  total: number;
  page: number;
  pages: number;
}

export interface AssetStatistics {
  totalAssets: number;
  assetsByType: Record<string, number>;
  averageConfidence: number;
  totalArea: number;
  highConfidenceAssets: number;
  recentDetections: number;
  villagesCovered: number;
}

export interface AssetAnalysisResponse {
  jobId: string;
  status: 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
  newAssets?: DetectedAsset[];
  analysisResults?: {
    totalAssetsDetected: number;
    confidence: number;
    processingTime: number;
  };
}

class AssetsAPI {
  /**
   * Get list of detected assets
   */
  async getAssets(params?: {
    skip?: number;
    limit?: number;
    filters?: {
      assetType?: string;
      villageId?: string;
      minConfidence?: number;
      dateFrom?: string;
      dateTo?: string;
      minArea?: number;
      maxArea?: number;
    };
    sortBy?: string;
    sortOrder?: string;
  }): Promise<AssetListResponse> {
    const queryParams = new URLSearchParams();
    
    if (params?.skip !== undefined) {
      queryParams.append('skip', params.skip.toString());
    }
    if (params?.limit !== undefined) {
      queryParams.append('limit', params.limit.toString());
    }
    if (params?.sortBy) {
      queryParams.append('sort_by', params.sortBy);
    }
    if (params?.sortOrder) {
      queryParams.append('sort_order', params.sortOrder);
    }

    // Add filters
    if (params?.filters) {
      Object.entries(params.filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') {
          queryParams.append(key, value.toString());
        }
      });
    }

    return apiClient.get<AssetListResponse>(`/assets?${queryParams.toString()}`);
  }

  /**
   * Get asset by ID
   */
  async getAssetById(assetId: string): Promise<DetectedAsset> {
    return apiClient.get<DetectedAsset>(`/assets/${assetId}`);
  }

  /**
   * Get assets for a specific village
   */
  async getAssetsByVillage(villageId: string): Promise<AssetListResponse> {
    return apiClient.get<AssetListResponse>(`/assets/village/${villageId}`);
  }

  /**
   * Analyze village assets using satellite imagery
   */
  async analyzeVillageAssets(villageId: string): Promise<AssetAnalysisResponse> {
    return apiClient.post<AssetAnalysisResponse>(`/assets/analyze`, { villageId });
  }

  /**
   * Get asset detection statistics
   */
  async getAssetStatistics(filters?: {
    dateFrom?: string;
    dateTo?: string;
    villageId?: string;
    assetType?: string;
  }): Promise<AssetStatistics> {
    const queryParams = new URLSearchParams();
    
    if (filters) {
      Object.entries(filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') {
          queryParams.append(key, value.toString());
        }
      });
    }

    return apiClient.get<AssetStatistics>(`/assets/statistics?${queryParams.toString()}`);
  }

  /**
   * Update asset information
   */
  async updateAsset(assetId: string, updates: Partial<DetectedAsset>): Promise<DetectedAsset> {
    return apiClient.patch<DetectedAsset>(`/assets/${assetId}`, updates);
  }

  /**
   * Delete asset
   */
  async deleteAsset(assetId: string): Promise<void> {
    return apiClient.delete<void>(`/assets/${assetId}`);
  }

  /**
   * Verify asset detection
   */
  async verifyAsset(assetId: string, verified: boolean, notes?: string): Promise<DetectedAsset> {
    return apiClient.post<DetectedAsset>(`/assets/${assetId}/verify`, {
      verified,
      notes,
    });
  }

  /**
   * Get asset detection confidence threshold settings
   */
  async getConfidenceSettings(): Promise<{
    minConfidence: number;
    autoApproveThreshold: number;
    reviewThreshold: number;
  }> {
    return apiClient.get('/assets/confidence-settings');
  }

  /**
   * Update confidence threshold settings
   */
  async updateConfidenceSettings(settings: {
    minConfidence?: number;
    autoApproveThreshold?: number;
    reviewThreshold?: number;
  }): Promise<void> {
    return apiClient.post('/assets/confidence-settings', settings);
  }

  /**
   * Export assets data
   */
  async exportAssets(params: {
    format: 'csv' | 'excel' | 'geojson';
    filters?: Record<string, any>;
  }): Promise<void> {
    const queryParams = new URLSearchParams();
    queryParams.append('format', params.format);
    
    if (params.filters) {
      Object.entries(params.filters).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') {
          queryParams.append(key, value.toString());
        }
      });
    }

    return apiClient.downloadFile(`/assets/export?${queryParams.toString()}`, `assets.${params.format}`);
  }

  /**
   * Get asset detection history for a village
   */
  async getAssetHistory(villageId: string, params?: {
    dateFrom?: string;
    dateTo?: string;
    assetType?: string;
  }): Promise<{
    history: Array<{
      date: string;
      assetsDetected: number;
      averageConfidence: number;
      totalArea: number;
    }>;
  }> {
    const queryParams = new URLSearchParams();
    
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== '') {
          queryParams.append(key, value.toString());
        }
      });
    }

    return apiClient.get(`/assets/village/${villageId}/history?${queryParams.toString()}`);
  }

  /**
   * Compare assets between time periods
   */
  async compareAssets(params: {
    villageId: string;
    periodFrom: string;
    periodTo: string;
    comparisonPeriodFrom: string;
    comparisonPeriodTo: string;
  }): Promise<{
    period1: AssetStatistics;
    period2: AssetStatistics;
    changes: {
      newAssets: number;
      removedAssets: number;
      modifiedAssets: number;
      areaChange: number;
    };
  }> {
    return apiClient.post('/assets/compare', params);
  }
}

export const assetsAPI = new AssetsAPI();
export default assetsAPI;