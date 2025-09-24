import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface MapLayer {
  id: string;
  name: string;
  type: 'vector' | 'raster' | 'wms';
  url: string;
  visible: boolean;
  opacity: number;
  zIndex: number;
  category: 'base' | 'administrative' | 'fra' | 'assets' | 'satellite';
}

export interface MapBounds {
  north: number;
  south: number;
  east: number;
  west: number;
}

export interface SelectedFeature {
  id: string;
  type: 'fra_claim' | 'asset' | 'village' | 'district' | 'state';
  properties: Record<string, any>;
  geometry: any;
}

export interface MapState {
  center: [number, number];
  zoom: number;
  bounds: MapBounds | null;
  activeLayers: string[];
  availableLayers: MapLayer[];
  selectedFeature: SelectedFeature | null;
  isDrawing: boolean;
  drawingMode: 'point' | 'polygon' | 'rectangle' | null;
  filters: Record<string, any>;
  searchResults: any[];
  isLoading: boolean;
  error: string | null;
}

const defaultLayers: MapLayer[] = [
  {
    id: 'osm',
    name: 'OpenStreetMap',
    type: 'raster',
    url: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    visible: true,
    opacity: 1,
    zIndex: 0,
    category: 'base'
  },
  {
    id: 'states',
    name: 'State Boundaries',
    type: 'vector',
    url: '/api/v1/gis/layers/states',
    visible: true,
    opacity: 0.7,
    zIndex: 1,
    category: 'administrative'
  },
  {
    id: 'districts',
    name: 'District Boundaries',
    type: 'vector',
    url: '/api/v1/gis/layers/districts',
    visible: false,
    opacity: 0.7,
    zIndex: 2,
    category: 'administrative'
  },
  {
    id: 'villages',
    name: 'Village Boundaries',
    type: 'vector',
    url: '/api/v1/gis/layers/villages',
    visible: false,
    opacity: 0.7,
    zIndex: 3,
    category: 'administrative'
  },
  {
    id: 'fra_claims',
    name: 'FRA Claims',
    type: 'vector',
    url: '/api/v1/gis/layers/fra_claims',
    visible: true,
    opacity: 0.8,
    zIndex: 4,
    category: 'fra'
  },
  {
    id: 'detected_assets',
    name: 'Detected Assets',
    type: 'vector',
    url: '/api/v1/gis/layers/detected_assets',
    visible: true,
    opacity: 0.8,
    zIndex: 5,
    category: 'assets'
  }
];

const initialState: MapState = {
  center: [20.5937, 78.9629], // Center of India
  zoom: 5,
  bounds: null,
  activeLayers: ['osm', 'states', 'fra_claims', 'detected_assets'],
  availableLayers: defaultLayers,
  selectedFeature: null,
  isDrawing: false,
  drawingMode: null,
  filters: {},
  searchResults: [],
  isLoading: false,
  error: null,
};

const mapSlice = createSlice({
  name: 'map',
  initialState,
  reducers: {
    setCenter: (state, action: PayloadAction<[number, number]>) => {
      state.center = action.payload;
    },
    setZoom: (state, action: PayloadAction<number>) => {
      state.zoom = action.payload;
    },
    setBounds: (state, action: PayloadAction<MapBounds>) => {
      state.bounds = action.payload;
    },
    toggleLayer: (state, action: PayloadAction<string>) => {
      const layerId = action.payload;
      const layer = state.availableLayers.find(l => l.id === layerId);
      
      if (layer) {
        layer.visible = !layer.visible;
        
        if (layer.visible && !state.activeLayers.includes(layerId)) {
          state.activeLayers.push(layerId);
        } else if (!layer.visible) {
          state.activeLayers = state.activeLayers.filter(id => id !== layerId);
        }
      }
    },
    setLayerOpacity: (state, action: PayloadAction<{ layerId: string; opacity: number }>) => {
      const { layerId, opacity } = action.payload;
      const layer = state.availableLayers.find(l => l.id === layerId);
      
      if (layer) {
        layer.opacity = opacity;
      }
    },
    setLayerZIndex: (state, action: PayloadAction<{ layerId: string; zIndex: number }>) => {
      const { layerId, zIndex } = action.payload;
      const layer = state.availableLayers.find(l => l.id === layerId);
      
      if (layer) {
        layer.zIndex = zIndex;
      }
    },
    addLayer: (state, action: PayloadAction<MapLayer>) => {
      state.availableLayers.push(action.payload);
      if (action.payload.visible) {
        state.activeLayers.push(action.payload.id);
      }
    },
    removeLayer: (state, action: PayloadAction<string>) => {
      const layerId = action.payload;
      state.availableLayers = state.availableLayers.filter(l => l.id !== layerId);
      state.activeLayers = state.activeLayers.filter(id => id !== layerId);
    },
    selectFeature: (state, action: PayloadAction<SelectedFeature | null>) => {
      state.selectedFeature = action.payload;
    },
    startDrawing: (state, action: PayloadAction<'point' | 'polygon' | 'rectangle'>) => {
      state.isDrawing = true;
      state.drawingMode = action.payload;
    },
    stopDrawing: (state) => {
      state.isDrawing = false;
      state.drawingMode = null;
    },
    setFilters: (state, action: PayloadAction<Record<string, any>>) => {
      state.filters = { ...state.filters, ...action.payload };
    },
    clearFilters: (state) => {
      state.filters = {};
    },
    setSearchResults: (state, action: PayloadAction<any[]>) => {
      state.searchResults = action.payload;
    },
    clearSearchResults: (state) => {
      state.searchResults = [];
    },
    setLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
    },
    setError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload;
    },
    fitToFeature: (state, action: PayloadAction<{ bounds: MapBounds; zoom?: number }>) => {
      const { bounds, zoom } = action.payload;
      state.bounds = bounds;
      if (zoom) {
        state.zoom = zoom;
      }
      // Calculate center from bounds
      state.center = [
        (bounds.north + bounds.south) / 2,
        (bounds.east + bounds.west) / 2
      ];
    },
    resetMap: (state) => {
      state.center = initialState.center;
      state.zoom = initialState.zoom;
      state.bounds = null;
      state.selectedFeature = null;
      state.isDrawing = false;
      state.drawingMode = null;
      state.filters = {};
      state.searchResults = [];
    },
  },
});

export const {
  setCenter,
  setZoom,
  setBounds,
  toggleLayer,
  setLayerOpacity,
  setLayerZIndex,
  addLayer,
  removeLayer,
  selectFeature,
  startDrawing,
  stopDrawing,
  setFilters,
  clearFilters,
  setSearchResults,
  clearSearchResults,
  setLoading,
  setError,
  fitToFeature,
  resetMap,
} = mapSlice.actions;

export default mapSlice.reducer;