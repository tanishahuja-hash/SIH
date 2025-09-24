# FRA Atlas & WebGIS Decision Support System

A comprehensive platform designed to digitize and modernize Forest Rights Act (FRA) management for tribal communities in India. The system combines AI-powered document processing, satellite imagery analysis, and interactive WebGIS capabilities.

## 🎯 Core Objectives

- **Digitize Legacy FRA Documents**: AI-powered OCR and NER for document processing
- **Map Forest Assets**: Satellite imagery analysis with computer vision
- **Interactive WebGIS Portal**: Real-time FRA data visualization and analysis
- **Smart Scheme Convergence**: Government welfare scheme integration
- **Decision Support**: Evidence-based FRA implementation guidance

## 👥 Target Users

- Forest Department Officials
- Tribal Community Members
- Government Administrators
- Policy Makers
- Field Officers

## 🏗️ System Architecture

### Backend Stack
- **Framework**: FastAPI (Python 3.9+)
- **Database**: PostgreSQL with PostGIS extension
- **Cache**: Redis for session management
- **Message Queue**: Celery with RabbitMQ
- **Storage**: MinIO for document storage
- **Container**: Docker with Kubernetes orchestration

### Frontend Stack
- **Framework**: React 18
- **Maps**: Leaflet/OpenLayers
- **Styling**: Material-UI/Tailwind CSS
- **State Management**: Redux/Zustand

### AI/ML Components
- **OCR**: Tesseract 5.0, EasyOCR, TrOCR
- **NLP**: SpaCy with custom FRA entity models
- **Computer Vision**: YOLOv8, U-Net, ResNet-50
- **Satellite Processing**: Google Earth Engine API

## 🚀 Quick Start

### Prerequisites
- Python 3.9+
- Node.js 16+
- Docker & Docker Compose
- PostgreSQL with PostGIS

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd fra-atlas-webgis
   ```

2. **Backend Setup**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Frontend Setup**
   ```bash
   cd frontend
   npm install
   ```

4. **Database Setup**
   ```bash
   docker-compose up -d postgres redis
   python manage.py migrate
   ```

5. **Start Development Servers**
   ```bash
   # Backend
   cd backend
   uvicorn main:app --reload --port 8000
   
   # Frontend
   cd frontend
   npm start
   ```

## 📁 Project Structure

```
fra-atlas-webgis/
├── backend/                    # FastAPI backend application
│   ├── app/                   # Main application package
│   │   ├── api/              # API endpoints
│   │   ├── core/             # Core configuration
│   │   ├── models/           # Database models
│   │   ├── services/         # Business logic
│   │   └── utils/            # Utility functions
│   ├── ai_models/            # ML/AI processing modules
│   ├── migrations/           # Database migrations
│   └── tests/               # Backend tests
├── frontend/                  # React frontend application
│   ├── src/                  # Source code
│   │   ├── components/       # React components
│   │   ├── pages/           # Page components
│   │   ├── services/        # API services
│   │   ├── store/           # Redux store
│   │   └── utils/           # Frontend utilities
│   └── public/              # Static assets
├── docker/                   # Docker configurations
├── docs/                     # Documentation
└── scripts/                  # Deployment scripts
```

## 🔧 Development

### Environment Variables

Create `.env` files in both backend and frontend directories:

**Backend (.env)**
```env
DATABASE_URL=postgresql://user:password@localhost:5432/fra_atlas
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=your-secret-key
JWT_SECRET=your-jwt-secret
MINIO_ENDPOINT=localhost:9000
GOOGLE_EARTH_ENGINE_KEY=your-gee-key
```

**Frontend (.env)**
```env
REACT_APP_API_URL=http://localhost:8000/api
REACT_APP_MAPBOX_TOKEN=your-mapbox-token
```

## 🧪 Testing

### Backend Tests
```bash
cd backend
pytest -v --cov=app tests/
```

### Frontend Tests
```bash
cd frontend
npm test
```

## 📚 API Documentation

Once the backend is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 🚀 Deployment

### Using Docker Compose
```bash
docker-compose up -d
```

### Production Deployment
See `docs/deployment.md` for detailed production deployment instructions.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

For support and questions:
- Create an issue in the GitHub repository
- Contact the development team
- Check the documentation in the `docs/` directory

## 🗺️ Roadmap

- [x] Project setup and architecture design
- [ ] Backend API development
- [ ] AI/ML model integration
- [ ] Frontend WebGIS interface
- [ ] Decision support system
- [ ] Testing and quality assurance
- [ ] Production deployment
- [ ] User training and documentation

---

**Made with ❤️ for FRA digitization and tribal community empowerment**