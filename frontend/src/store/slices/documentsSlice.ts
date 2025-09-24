import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { documentsAPI } from '../../services/documentsAPI';

export interface DocumentUpload {
  jobId: string;
  fileName: string;
  fileSize: number;
  status: 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
  progress?: number;
  confidenceScore?: number;
  extractedData?: Record<string, any>;
  errorMessage?: string;
  uploadedAt: string;
}

export interface DocumentsState {
  uploads: DocumentUpload[];
  currentUpload: DocumentUpload | null;
  isUploading: boolean;
  uploadProgress: number;
  processingJobs: Record<string, DocumentUpload>;
  filters: {
    status?: string;
    dateFrom?: string;
    dateTo?: string;
    fileName?: string;
  };
  pagination: {
    page: number;
    limit: number;
    total: number;
  };
  isLoading: boolean;
  error: string | null;
}

const initialState: DocumentsState = {
  uploads: [],
  currentUpload: null,
  isUploading: false,
  uploadProgress: 0,
  processingJobs: {},
  filters: {},
  pagination: {
    page: 1,
    limit: 20,
    total: 0,
  },
  isLoading: false,
  error: null,
};

// Async thunks
export const uploadDocument = createAsyncThunk(
  'documents/upload',
  async (
    { file, metadata }: { file: File; metadata?: Record<string, any> },
    { rejectWithValue }
  ) => {
    try {
      const response = await documentsAPI.uploadDocument(file, metadata);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Upload failed');
    }
  }
);

export const getProcessingStatus = createAsyncThunk(
  'documents/getProcessingStatus',
  async (jobId: string, { rejectWithValue }) => {
    try {
      const response = await documentsAPI.getProcessingStatus(jobId);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to get status');
    }
  }
);

export const getProcessingResults = createAsyncThunk(
  'documents/getProcessingResults',
  async (jobId: string, { rejectWithValue }) => {
    try {
      const response = await documentsAPI.getProcessingResults(jobId);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to get results');
    }
  }
);

export const validateExtractedData = createAsyncThunk(
  'documents/validateExtractedData',
  async (data: Record<string, any>, { rejectWithValue }) => {
    try {
      const response = await documentsAPI.validateExtractedData(data);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Validation failed');
    }
  }
);

export const listDocuments = createAsyncThunk(
  'documents/listDocuments',
  async (
    params: {
      skip?: number;
      limit?: number;
      statusFilter?: string;
    },
    { rejectWithValue }
  ) => {
    try {
      const response = await documentsAPI.listDocuments(params);
      return response;
    } catch (error: any) {
      return rejectWithValue(error.response?.data?.message || 'Failed to list documents');
    }
  }
);

const documentsSlice = createSlice({
  name: 'documents',
  initialState,
  reducers: {
    setCurrentUpload: (state, action: PayloadAction<DocumentUpload | null>) => {
      state.currentUpload = action.payload;
    },
    updateUploadProgress: (state, action: PayloadAction<number>) => {
      state.uploadProgress = action.payload;
    },
    addProcessingJob: (state, action: PayloadAction<DocumentUpload>) => {
      const job = action.payload;
      state.processingJobs[job.jobId] = job;
      state.uploads.unshift(job);
    },
    updateProcessingJob: (state, action: PayloadAction<Partial<DocumentUpload> & { jobId: string }>) => {
      const { jobId, ...updates } = action.payload;
      if (state.processingJobs[jobId]) {
        state.processingJobs[jobId] = { ...state.processingJobs[jobId], ...updates };
        
        // Update in uploads array as well
        const uploadIndex = state.uploads.findIndex(upload => upload.jobId === jobId);
        if (uploadIndex !== -1) {
          state.uploads[uploadIndex] = { ...state.uploads[uploadIndex], ...updates };
        }
      }
    },
    removeProcessingJob: (state, action: PayloadAction<string>) => {
      const jobId = action.payload;
      delete state.processingJobs[jobId];
      state.uploads = state.uploads.filter(upload => upload.jobId !== jobId);
    },
    setFilters: (state, action: PayloadAction<Partial<DocumentsState['filters']>>) => {
      state.filters = { ...state.filters, ...action.payload };
    },
    clearFilters: (state) => {
      state.filters = {};
    },
    setPagination: (state, action: PayloadAction<Partial<DocumentsState['pagination']>>) => {
      state.pagination = { ...state.pagination, ...action.payload };
    },
    clearError: (state) => {
      state.error = null;
    },
    resetUploadState: (state) => {
      state.currentUpload = null;
      state.isUploading = false;
      state.uploadProgress = 0;
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    // Upload document cases
    builder
      .addCase(uploadDocument.pending, (state) => {
        state.isUploading = true;
        state.uploadProgress = 0;
        state.error = null;
      })
      .addCase(uploadDocument.fulfilled, (state, action) => {
        state.isUploading = false;
        state.uploadProgress = 100;
        
        const newUpload: DocumentUpload = {
          jobId: action.payload.jobId,
          fileName: action.payload.fileName,
          fileSize: action.payload.fileSize,
          status: action.payload.status as any,
          uploadedAt: new Date().toISOString(),
        };
        
        state.currentUpload = newUpload;
        state.uploads.unshift(newUpload);
        state.processingJobs[newUpload.jobId] = newUpload;
      })
      .addCase(uploadDocument.rejected, (state, action) => {
        state.isUploading = false;
        state.uploadProgress = 0;
        state.error = action.payload as string;
      })
      
      // Get processing status cases
      .addCase(getProcessingStatus.fulfilled, (state, action) => {
        const jobData = action.payload;
        if (state.processingJobs[jobData.jobId]) {
          state.processingJobs[jobData.jobId] = {
            ...state.processingJobs[jobData.jobId],
            status: jobData.status,
            progress: jobData.progress,
            confidenceScore: jobData.confidenceScore,
            extractedData: jobData.extractedData,
          };
          
          // Update in uploads array
          const uploadIndex = state.uploads.findIndex(upload => upload.jobId === jobData.jobId);
          if (uploadIndex !== -1) {
            state.uploads[uploadIndex] = state.processingJobs[jobData.jobId];
          }
        }
      })
      
      // Get processing results cases
      .addCase(getProcessingResults.fulfilled, (state, action) => {
        const jobData = action.payload;
        if (state.processingJobs[jobData.jobId]) {
          state.processingJobs[jobData.jobId] = {
            ...state.processingJobs[jobData.jobId],
            status: jobData.status,
            confidenceScore: jobData.confidenceScore,
            extractedData: jobData.extractedData,
          };
          
          // Update in uploads array
          const uploadIndex = state.uploads.findIndex(upload => upload.jobId === jobData.jobId);
          if (uploadIndex !== -1) {
            state.uploads[uploadIndex] = state.processingJobs[jobData.jobId];
          }
        }
      })
      
      // List documents cases
      .addCase(listDocuments.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(listDocuments.fulfilled, (state, action) => {
        state.isLoading = false;
        state.uploads = action.payload.documents || [];
        state.pagination.total = action.payload.total || 0;
      })
      .addCase(listDocuments.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      });
  },
});

export const {
  setCurrentUpload,
  updateUploadProgress,
  addProcessingJob,
  updateProcessingJob,
  removeProcessingJob,
  setFilters,
  clearFilters,
  setPagination,
  clearError,
  resetUploadState,
} = documentsSlice.actions;

export default documentsSlice.reducer;