import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { assetsAPI } from '../../services/assetsAPI';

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

export interface AssetFilters {
  assetType?: string;
  villageId?: string;
  minConfidence?: number;
  dateFrom?: string;
  dateTo?: string;
  minArea?: number;
  maxArea?: number;
}

export interface AssetsState {
  assets: DetectedAsset[];
  selectedAsset: DetectedAsset | null;
  filters: AssetFilters;
  viewMode: 'list' | 'map' | 'grid';
  sortBy: 'detectionDate' | 'confidenceScore' | 'areaHectares' | 'assetType';
  sortOrder: 'asc' | 'desc';
  pagination: {
    page: number;
    limit: number;
    total: number;
  };
  statistics: {
    totalAssets: number;
    assetsByType: Record<string, number>;
    averageConfidence: number;
    totalArea: number;
    highConfidenceAssets: number;
  };
  isLoading: boolean;
  isAnalyzing: boolean;
  error: string | null;
}

const initialState: AssetsState = {
  assets: [],
  selectedAsset: null,
  filters: {},
  viewMode: 'list',
  sortBy: 'detectionDate',
  sortOrder: 'desc',
  pagination: {
    page: 1,
    limit: 20,
    total: 0,
  },
  statistics: {
    totalAssets: 0,
    assetsByType: {},
    averageConfidence: 0,
    totalArea: 0,
    highConfidenceAssets: 0,
  },
  isLoading: false,
  isAnalyzing: false,
  error: null,
};

// Async thunks
export const fetchAssets = createAsyncThunk(
  'assets/fetchAssets',
  async (
    params: {
      skip?: number;
      limit?: number;
      filters?: AssetFilters;
      sortBy?: string;
      sortOrder?: string;
    },
    { rejectWithValue }
  ) => {
    try {
      const response = await assetsAPI.getAssets(params);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to fetch assets');
    }
  }
);

export const fetchAssetById = createAsyncThunk(
  'assets/fetchAssetById',
  async (assetId: string, { rejectWithValue }) => {
    try {
      const response = await assetsAPI.getAssetById(assetId);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to fetch asset');
    }
  }
);

export const fetchAssetsByVillage = createAsyncThunk(
  'assets/fetchAssetsByVillage',
  async (villageId: string, { rejectWithValue }) => {
    try {
      const response = await assetsAPI.getAssetsByVillage(villageId);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to fetch village assets');
    }
  }
);

export const analyzeVillageAssets = createAsyncThunk(
  'assets/analyzeVillageAssets',
  async (villageId: string, { rejectWithValue }) => {
    try {
      const response = await assetsAPI.analyzeVillageAssets(villageId);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to analyze village assets');
    }
  }
);

export const fetchAssetStatistics = createAsyncThunk(
  'assets/fetchAssetStatistics',
  async (filters?: AssetFilters, { rejectWithValue }) => {
    try {
      const response = await assetsAPI.getAssetStatistics(filters);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to fetch statistics');
    }
  }
);

const assetsSlice = createSlice({
  name: 'assets',
  initialState,
  reducers: {
    setSelectedAsset: (state, action: PayloadAction<DetectedAsset | null>) => {
      state.selectedAsset = action.payload;
    },
    setFilters: (state, action: PayloadAction<Partial<AssetFilters>>) => {
      state.filters = { ...state.filters, ...action.payload };
    },
    clearFilters: (state) => {
      state.filters = {};
    },
    setViewMode: (state, action: PayloadAction<'list' | 'map' | 'grid'>) => {
      state.viewMode = action.payload;
    },
    setSorting: (state, action: PayloadAction<{ sortBy: string; sortOrder: 'asc' | 'desc' }>) => {
      state.sortBy = action.payload.sortBy as any;
      state.sortOrder = action.payload.sortOrder;
    },
    setPagination: (state, action: PayloadAction<Partial<AssetsState['pagination']>>) => {
      state.pagination = { ...state.pagination, ...action.payload };
    },
    addAsset: (state, action: PayloadAction<DetectedAsset>) => {
      state.assets.unshift(action.payload);
      state.pagination.total += 1;
    },
    updateAsset: (state, action: PayloadAction<DetectedAsset>) => {
      const index = state.assets.findIndex(asset => asset.id === action.payload.id);
      if (index !== -1) {
        state.assets[index] = action.payload;
      }
      
      if (state.selectedAsset?.id === action.payload.id) {
        state.selectedAsset = action.payload;
      }
    },
    removeAsset: (state, action: PayloadAction<string>) => {
      const assetId = action.payload;
      state.assets = state.assets.filter(asset => asset.id !== assetId);
      state.pagination.total = Math.max(0, state.pagination.total - 1);
      
      if (state.selectedAsset?.id === assetId) {
        state.selectedAsset = null;
      }
    },
    clearError: (state) => {
      state.error = null;
    },
    resetAssets: (state) => {
      state.assets = [];
      state.selectedAsset = null;
      state.filters = {};
      state.pagination = initialState.pagination;
      state.statistics = initialState.statistics;
    },
  },
  extraReducers: (builder) => {
    // Fetch assets cases
    builder
      .addCase(fetchAssets.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchAssets.fulfilled, (state, action) => {
        state.isLoading = false;
        state.assets = action.payload.assets || [];
        state.pagination.total = action.payload.total || 0;
      })
      .addCase(fetchAssets.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      
      // Fetch asset by ID cases
      .addCase(fetchAssetById.fulfilled, (state, action) => {
        state.selectedAsset = action.payload;
      })
      .addCase(fetchAssetById.rejected, (state, action) => {
        state.error = action.payload as string;
      })
      
      // Fetch assets by village cases
      .addCase(fetchAssetsByVillage.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchAssetsByVillage.fulfilled, (state, action) => {
        state.isLoading = false;
        state.assets = action.payload.assets || [];
        state.pagination.total = action.payload.total || 0;
      })
      .addCase(fetchAssetsByVillage.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      
      // Analyze village assets cases
      .addCase(analyzeVillageAssets.pending, (state) => {
        state.isAnalyzing = true;
        state.error = null;
      })
      .addCase(analyzeVillageAssets.fulfilled, (state, action) => {
        state.isAnalyzing = false;
        // Add newly detected assets to the list
        if (action.payload.newAssets) {
          state.assets = [...action.payload.newAssets, ...state.assets];
          state.pagination.total += action.payload.newAssets.length;
        }
      })
      .addCase(analyzeVillageAssets.rejected, (state, action) => {
        state.isAnalyzing = false;
        state.error = action.payload as string;
      })
      
      // Fetch statistics cases
      .addCase(fetchAssetStatistics.fulfilled, (state, action) => {
        state.statistics = action.payload;
      })
      .addCase(fetchAssetStatistics.rejected, (state, action) => {
        state.error = action.payload as string;
      });
  },
});

export const {
  setSelectedAsset,
  setFilters,
  clearFilters,
  setViewMode,
  setSorting,
  setPagination,
  addAsset,
  updateAsset,
  removeAsset,
  clearError,
  resetAssets,
} = assetsSlice.actions;

export default assetsSlice.reducer;