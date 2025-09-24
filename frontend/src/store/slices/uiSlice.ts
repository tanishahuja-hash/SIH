import { createSlice, PayloadAction } from '@reduxjs/toolkit';

export interface Notification {
  id: string;
  type: 'success' | 'error' | 'warning' | 'info';
  title: string;
  message: string;
  duration?: number;
  autoClose?: boolean;
  timestamp: number;
}

export interface Modal {
  id: string;
  type: 'confirm' | 'alert' | 'custom';
  title: string;
  content: string;
  onConfirm?: () => void;
  onCancel?: () => void;
  confirmText?: string;
  cancelText?: string;
  size?: 'small' | 'medium' | 'large';
}

export interface Sidebar {
  isOpen: boolean;
  isCollapsed: boolean;
  activeSection: string;
}

export interface UIState {
  theme: 'light' | 'dark' | 'system';
  sidebar: Sidebar;
  notifications: Notification[];
  modals: Modal[];
  isLoading: boolean;
  loadingMessage: string;
  pageTitle: string;
  breadcrumbs: Array<{ label: string; href?: string }>;
  globalSearch: {
    isOpen: boolean;
    query: string;
    results: any[];
    isSearching: boolean;
  };
  layout: {
    headerHeight: number;
    sidebarWidth: number;
    footerHeight: number;
  };
  preferences: {
    language: string;
    dateFormat: string;
    timezone: string;
    mapDefaultView: [number, number];
    mapDefaultZoom: number;
  };
}

const initialState: UIState = {
  theme: 'light',
  sidebar: {
    isOpen: true,
    isCollapsed: false,
    activeSection: 'dashboard',
  },
  notifications: [],
  modals: [],
  isLoading: false,
  loadingMessage: '',
  pageTitle: 'FRA Atlas & WebGIS',
  breadcrumbs: [],
  globalSearch: {
    isOpen: false,
    query: '',
    results: [],
    isSearching: false,
  },
  layout: {
    headerHeight: 64,
    sidebarWidth: 256,
    footerHeight: 48,
  },
  preferences: {
    language: 'en',
    dateFormat: 'DD/MM/YYYY',
    timezone: 'Asia/Kolkata',
    mapDefaultView: [20.5937, 78.9629],
    mapDefaultZoom: 5,
  },
};

const uiSlice = createSlice({
  name: 'ui',
  initialState,
  reducers: {
    // Theme actions
    setTheme: (state, action: PayloadAction<'light' | 'dark' | 'system'>) => {
      state.theme = action.payload;
    },
    toggleTheme: (state) => {
      state.theme = state.theme === 'light' ? 'dark' : 'light';
    },
    
    // Sidebar actions
    toggleSidebar: (state) => {
      state.sidebar.isOpen = !state.sidebar.isOpen;
    },
    setSidebarOpen: (state, action: PayloadAction<boolean>) => {
      state.sidebar.isOpen = action.payload;
    },
    toggleSidebarCollapse: (state) => {
      state.sidebar.isCollapsed = !state.sidebar.isCollapsed;
    },
    setSidebarCollapsed: (state, action: PayloadAction<boolean>) => {
      state.sidebar.isCollapsed = action.payload;
    },
    setActiveSection: (state, action: PayloadAction<string>) => {
      state.sidebar.activeSection = action.payload;
    },
    
    // Notification actions
    addNotification: (state, action: PayloadAction<Omit<Notification, 'id' | 'timestamp'>>) => {
      const notification: Notification = {
        ...action.payload,
        id: `notification_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
        timestamp: Date.now(),
        autoClose: action.payload.autoClose !== false,
        duration: action.payload.duration || 5000,
      };
      state.notifications.push(notification);
    },
    removeNotification: (state, action: PayloadAction<string>) => {
      state.notifications = state.notifications.filter(n => n.id !== action.payload);
    },
    clearNotifications: (state) => {
      state.notifications = [];
    },
    
    // Modal actions
    showModal: (state, action: PayloadAction<Omit<Modal, 'id'>>) => {
      const modal: Modal = {
        ...action.payload,
        id: `modal_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
      };
      state.modals.push(modal);
    },
    hideModal: (state, action: PayloadAction<string>) => {
      state.modals = state.modals.filter(m => m.id !== action.payload);
    },
    hideAllModals: (state) => {
      state.modals = [];
    },
    
    // Loading actions
    setLoading: (state, action: PayloadAction<boolean>) => {
      state.isLoading = action.payload;
      if (!action.payload) {
        state.loadingMessage = '';
      }
    },
    setLoadingMessage: (state, action: PayloadAction<string>) => {
      state.loadingMessage = action.payload;
      state.isLoading = true;
    },
    
    // Page metadata actions
    setPageTitle: (state, action: PayloadAction<string>) => {
      state.pageTitle = action.payload;
      // Update document title
      if (typeof document !== 'undefined') {
        document.title = `${action.payload} - FRA Atlas & WebGIS`;
      }
    },
    setBreadcrumbs: (state, action: PayloadAction<Array<{ label: string; href?: string }>>) => {
      state.breadcrumbs = action.payload;
    },
    addBreadcrumb: (state, action: PayloadAction<{ label: string; href?: string }>) => {
      state.breadcrumbs.push(action.payload);
    },
    clearBreadcrumbs: (state) => {
      state.breadcrumbs = [];
    },
    
    // Global search actions
    toggleGlobalSearch: (state) => {
      state.globalSearch.isOpen = !state.globalSearch.isOpen;
      if (!state.globalSearch.isOpen) {
        state.globalSearch.query = '';
        state.globalSearch.results = [];
      }
    },
    setGlobalSearchOpen: (state, action: PayloadAction<boolean>) => {
      state.globalSearch.isOpen = action.payload;
      if (!action.payload) {
        state.globalSearch.query = '';
        state.globalSearch.results = [];
      }
    },
    setGlobalSearchQuery: (state, action: PayloadAction<string>) => {
      state.globalSearch.query = action.payload;
    },
    setGlobalSearchResults: (state, action: PayloadAction<any[]>) => {
      state.globalSearch.results = action.payload;
    },
    setGlobalSearching: (state, action: PayloadAction<boolean>) => {
      state.globalSearch.isSearching = action.payload;
    },
    
    // Layout actions
    setLayoutDimensions: (state, action: PayloadAction<Partial<UIState['layout']>>) => {
      state.layout = { ...state.layout, ...action.payload };
    },
    
    // Preferences actions
    setPreferences: (state, action: PayloadAction<Partial<UIState['preferences']>>) => {
      state.preferences = { ...state.preferences, ...action.payload };
    },
    setLanguage: (state, action: PayloadAction<string>) => {
      state.preferences.language = action.payload;
    },
    setDateFormat: (state, action: PayloadAction<string>) => {
      state.preferences.dateFormat = action.payload;
    },
    setTimezone: (state, action: PayloadAction<string>) => {
      state.preferences.timezone = action.payload;
    },
    
    // Utility actions
    showSuccessNotification: (state, action: PayloadAction<string>) => {
      const notification: Notification = {
        id: `notification_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
        type: 'success',
        title: 'Success',
        message: action.payload,
        timestamp: Date.now(),
        autoClose: true,
        duration: 3000,
      };
      state.notifications.push(notification);
    },
    showErrorNotification: (state, action: PayloadAction<string>) => {
      const notification: Notification = {
        id: `notification_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
        type: 'error',
        title: 'Error',
        message: action.payload,
        timestamp: Date.now(),
        autoClose: true,
        duration: 5000,
      };
      state.notifications.push(notification);
    },
    showWarningNotification: (state, action: PayloadAction<string>) => {
      const notification: Notification = {
        id: `notification_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
        type: 'warning',
        title: 'Warning',
        message: action.payload,
        timestamp: Date.now(),
        autoClose: true,
        duration: 4000,
      };
      state.notifications.push(notification);
    },
    showInfoNotification: (state, action: PayloadAction<string>) => {
      const notification: Notification = {
        id: `notification_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
        type: 'info',
        title: 'Info',
        message: action.payload,
        timestamp: Date.now(),
        autoClose: true,
        duration: 3000,
      };
      state.notifications.push(notification);
    },
  },
});

export const {
  // Theme
  setTheme,
  toggleTheme,
  
  // Sidebar
  toggleSidebar,
  setSidebarOpen,
  toggleSidebarCollapse,
  setSidebarCollapsed,
  setActiveSection,
  
  // Notifications
  addNotification,
  removeNotification,
  clearNotifications,
  showSuccessNotification,
  showErrorNotification,
  showWarningNotification,
  showInfoNotification,
  
  // Modals
  showModal,
  hideModal,
  hideAllModals,
  
  // Loading
  setLoading,
  setLoadingMessage,
  
  // Page metadata
  setPageTitle,
  setBreadcrumbs,
  addBreadcrumb,
  clearBreadcrumbs,
  
  // Global search
  toggleGlobalSearch,
  setGlobalSearchOpen,
  setGlobalSearchQuery,
  setGlobalSearchResults,
  setGlobalSearching,
  
  // Layout
  setLayoutDimensions,
  
  // Preferences
  setPreferences,
  setLanguage,
  setDateFormat,
  setTimezone,
} = uiSlice.actions;

export default uiSlice.reducer;