import apiClient from './apiClient';

export interface DocumentUploadResponse {
  jobId: string;
  fileName: string;
  fileSize: number;
  status: string;
}

export interface DocumentProcessingStatus {
  jobId: string;
  status: 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
  progress?: number;
  message?: string;
  confidenceScore?: number;
  extractedData?: Record<string, any>;
}

export interface DocumentProcessingResults {
  jobId: string;
  status: string;
  confidenceScore: number;
  extractedData: Record<string, any>;
}

export interface ValidationResponse {
  valid: boolean;
  corrections: any[];
  confidence: number;
}

export interface DocumentListResponse {
  total: number;
  documents: any[];
  page: number;
  pages: number;
}

class DocumentsAPI {
  /**
   * Upload document for processing
   */
  async uploadDocument(
    file: File,
    metadata?: Record<string, any>,
    onProgress?: (progressEvent: any) => void
  ): Promise<DocumentUploadResponse> {
    return apiClient.uploadFile<DocumentUploadResponse>(
      '/documents/upload',
      file,
      metadata,
      onProgress
    );
  }

  /**
   * Get document processing status
   */
  async getProcessingStatus(jobId: string): Promise<DocumentProcessingStatus> {
    return apiClient.get<DocumentProcessingStatus>(`/documents/status/${jobId}`);
  }

  /**
   * Get document processing results
   */
  async getProcessingResults(jobId: string): Promise<DocumentProcessingResults> {
    return apiClient.get<DocumentProcessingResults>(`/documents/results/${jobId}`);
  }

  /**
   * Validate extracted data
   */
  async validateExtractedData(data: Record<string, any>): Promise<ValidationResponse> {
    return apiClient.post<ValidationResponse>('/documents/validate', data);
  }

  /**
   * List processed documents
   */
  async listDocuments(params: {
    skip?: number;
    limit?: number;
    statusFilter?: string;
  }): Promise<DocumentListResponse> {
    const queryParams = new URLSearchParams();
    
    if (params.skip !== undefined) {
      queryParams.append('skip', params.skip.toString());
    }
    if (params.limit !== undefined) {
      queryParams.append('limit', params.limit.toString());
    }
    if (params.statusFilter) {
      queryParams.append('status_filter', params.statusFilter);
    }

    return apiClient.get<DocumentListResponse>(`/documents?${queryParams.toString()}`);
  }

  /**
   * Delete document processing job
   */
  async deleteDocument(jobId: string): Promise<void> {
    return apiClient.delete<void>(`/documents/${jobId}`);
  }

  /**
   * Download processed document
   */
  async downloadDocument(jobId: string, filename?: string): Promise<void> {
    return apiClient.downloadFile(`/documents/download/${jobId}`, filename);
  }

  /**
   * Get document processing statistics
   */
  async getProcessingStatistics(params?: {
    dateFrom?: string;
    dateTo?: string;
  }): Promise<{
    totalProcessed: number;
    successRate: number;
    averageConfidence: number;
    processingTimeAverage: number;
    statusBreakdown: Record<string, number>;
  }> {
    const queryParams = new URLSearchParams();
    
    if (params?.dateFrom) {
      queryParams.append('date_from', params.dateFrom);
    }
    if (params?.dateTo) {
      queryParams.append('date_to', params.dateTo);
    }

    return apiClient.get(`/documents/statistics?${queryParams.toString()}`);
  }

  /**
   * Retry failed document processing
   */
  async retryProcessing(jobId: string): Promise<DocumentProcessingStatus> {
    return apiClient.post<DocumentProcessingStatus>(`/documents/retry/${jobId}`);
  }

  /**
   * Bulk upload documents
   */
  async bulkUploadDocuments(
    files: File[],
    metadata?: Record<string, any>,
    onProgress?: (progressEvent: any) => void
  ): Promise<DocumentUploadResponse[]> {
    const formData = new FormData();
    
    files.forEach((file, index) => {
      formData.append(`files`, file);
    });

    if (metadata) {
      formData.append('metadata', JSON.stringify(metadata));
    }

    return apiClient.post<DocumentUploadResponse[]>(
      '/documents/bulk-upload',
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        onUploadProgress: onProgress,
      }
    );
  }

  /**
   * Get supported file types
   */
  async getSupportedFileTypes(): Promise<{
    types: string[];
    maxSize: number;
    description: string;
  }> {
    return apiClient.get('/documents/supported-types');
  }

  /**
   * Get OCR language options
   */
  async getOCRLanguages(): Promise<{
    languages: Array<{
      code: string;
      name: string;
      available: boolean;
    }>;
  }> {
    return apiClient.get('/documents/ocr-languages');
  }
}

export const documentsAPI = new DocumentsAPI();
export default documentsAPI;