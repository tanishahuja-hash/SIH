from sqlalchemy import text, func
from sqlalchemy.orm import Session
from geoalchemy2 import Geometry
from geoalchemy2.functions import ST_AsGeoJSON, ST_Transform, ST_Intersects, ST_Contains, ST_Within, ST_Buffer
from typing import Dict, List, Any, Optional, Tuple
import json
import logging
from shapely.geometry import shape, Point, Polygon, MultiPolygon
from shapely import wkt

from app.core.database import get_db
from app.models.administrative import State, District, Village
from app.models.fra_claim import FRAClaim
from app.models.detected_asset import DetectedAsset

logger = logging.getLogger(__name__)


class SpatialQueryService:
    \"\"\"Service for spatial queries and GIS operations.\"\"\"
    
    def __init__(self):
        self.srid = 4326  # WGS84
        self.web_mercator_srid = 3857
    
    def get_layer_features(
        self, 
        layer_name: str, 
        bbox: Optional[Tuple[float, float, float, float]] = None,
        limit: int = 100,
        db: Session = None
    ) -> Dict[str, Any]:
        \"\"\"
        Get features from a specific layer with optional bounding box filter.
        
        Args:
            layer_name: Name of the layer
            bbox: Bounding box (minx, miny, maxx, maxy)
            limit: Maximum number of features
            db: Database session
            
        Returns:
            GeoJSON FeatureCollection
        \"\"\"
        try:
            layer_map = {
                'states': State,
                'districts': District,
                'villages': Village,
                'fra_claims': FRAClaim,
                'detected_assets': DetectedAsset
            }
            
            if layer_name not in layer_map:
                raise ValueError(f\"Unknown layer: {layer_name}\")
            
            model = layer_map[layer_name]
            
            # Build query
            query = db.query(
                model.id,
                ST_AsGeoJSON(model.geometry).label('geojson')
            )
            
            # Add model-specific fields
            if layer_name == 'states':
                query = query.add_columns(model.name, model.code)
            elif layer_name == 'districts':
                query = query.add_columns(model.name, model.code)
            elif layer_name == 'villages':
                query = query.add_columns(model.name, model.population, model.tribal_population)
            elif layer_name == 'fra_claims':
                query = query.add_columns(
                    model.claim_number, model.holder_name, model.claim_type,
                    model.area_hectares, model.status
                )
            elif layer_name == 'detected_assets':
                query = query.add_columns(
                    model.asset_type, model.confidence_score, 
                    model.detection_date, model.satellite_source
                )
            
            # Apply bounding box filter
            if bbox and hasattr(model, 'geometry'):
                minx, miny, maxx, maxy = bbox
                bbox_geom = func.ST_MakeEnvelope(minx, miny, maxx, maxy, self.srid)
                query = query.filter(ST_Intersects(model.geometry, bbox_geom))
            
            # Apply limit
            query = query.limit(limit)
            
            # Execute query
            results = query.all()
            
            # Convert to GeoJSON
            features = []
            for result in results:
                if result.geojson:
                    geometry = json.loads(result.geojson)
                    
                    # Build properties based on layer
                    properties = {'id': str(result.id)}
                    
                    if layer_name in ['states', 'districts']:
                        properties.update({
                            'name': result.name,
                            'code': result.code
                        })
                    elif layer_name == 'villages':
                        properties.update({
                            'name': result.name,
                            'population': result.population,
                            'tribal_population': result.tribal_population,
                            'tribal_percentage': (result.tribal_population / result.population * 100) if result.population else 0
                        })
                    elif layer_name == 'fra_claims':
                        properties.update({
                            'claim_number': result.claim_number,
                            'holder_name': result.holder_name,
                            'claim_type': result.claim_type,
                            'area_hectares': float(result.area_hectares),
                            'status': result.status
                        })
                    elif layer_name == 'detected_assets':
                        properties.update({
                            'asset_type': result.asset_type,
                            'confidence_score': result.confidence_score,
                            'detection_date': result.detection_date.isoformat() if result.detection_date else None,
                            'satellite_source': result.satellite_source
                        })
                    
                    features.append({
                        'type': 'Feature',
                        'id': str(result.id),
                        'geometry': geometry,
                        'properties': properties
                    })
            
            return {
                'type': 'FeatureCollection',
                'features': features,
                'metadata': {
                    'layer': layer_name,
                    'count': len(features),
                    'bbox': bbox,
                    'limit': limit
                }
            }
            
        except Exception as e:
            logger.error(f\"Error getting layer features: {e}\")
            raise
    
    def spatial_query(
        self,
        geometry: Dict[str, Any],
        layers: List[str],
        operation: str = 'intersects',
        buffer_distance: float = 0,
        db: Session = None
    ) -> Dict[str, Any]:
        \"\"\"
        Perform spatial query on multiple layers.
        
        Args:
            geometry: GeoJSON geometry
            layers: List of layer names to query
            operation: Spatial operation (intersects, contains, within)
            buffer_distance: Buffer distance in meters
            db: Database session
            
        Returns:
            Query results grouped by layer
        \"\"\"
        try:
            # Convert GeoJSON geometry to WKT
            shapely_geom = shape(geometry)
            wkt_geom = shapely_geom.wkt
            
            # Create PostGIS geometry
            query_geom = func.ST_GeomFromText(wkt_geom, self.srid)
            
            # Apply buffer if specified
            if buffer_distance > 0:
                # Transform to Web Mercator for buffering (meters)
                query_geom = ST_Transform(query_geom, self.web_mercator_srid)
                query_geom = ST_Buffer(query_geom, buffer_distance)
                query_geom = ST_Transform(query_geom, self.srid)
            
            results = {}
            
            for layer_name in layers:
                try:
                    layer_results = self._query_layer_spatially(
                        layer_name, query_geom, operation, db
                    )
                    results[layer_name] = layer_results
                except Exception as e:
                    logger.warning(f\"Error querying layer {layer_name}: {e}\")
                    results[layer_name] = []
            
            return {
                'type': 'SpatialQueryResult',
                'query': {
                    'geometry': geometry,
                    'operation': operation,
                    'buffer_distance': buffer_distance,
                    'layers': layers
                },
                'results': results,
                'total_features': sum(len(features) for features in results.values())
            }
            
        except Exception as e:
            logger.error(f\"Spatial query error: {e}\")
            raise
    
    def _query_layer_spatially(
        self,
        layer_name: str,
        query_geom,
        operation: str,
        db: Session
    ) -> List[Dict[str, Any]]:
        \"\"\"
        Query a specific layer with spatial operation.
        \"\"\"
        layer_map = {
            'states': State,
            'districts': District,
            'villages': Village,
            'fra_claims': FRAClaim,
            'detected_assets': DetectedAsset
        }
        
        if layer_name not in layer_map:
            return []
        
        model = layer_map[layer_name]
        
        # Build spatial query
        query = db.query(
            model.id,
            ST_AsGeoJSON(model.geometry).label('geojson')
        )
        
        # Add model-specific fields
        if layer_name == 'states':
            query = query.add_columns(model.name, model.code)
        elif layer_name == 'districts':
            query = query.add_columns(model.name, model.code)
        elif layer_name == 'villages':
            query = query.add_columns(model.name, model.population)
        elif layer_name == 'fra_claims':
            query = query.add_columns(
                model.claim_number, model.holder_name, model.status
            )
        elif layer_name == 'detected_assets':
            query = query.add_columns(
                model.asset_type, model.confidence_score
            )
        
        # Apply spatial filter
        if operation == 'intersects':
            query = query.filter(ST_Intersects(model.geometry, query_geom))
        elif operation == 'contains':
            query = query.filter(ST_Contains(model.geometry, query_geom))
        elif operation == 'within':
            query = query.filter(ST_Within(model.geometry, query_geom))
        
        # Execute query
        results = query.all()
        
        # Convert to feature list
        features = []
        for result in results:
            if result.geojson:
                geometry = json.loads(result.geojson)
                
                properties = {'id': str(result.id)}
                
                # Add layer-specific properties
                if hasattr(result, 'name'):
                    properties['name'] = result.name
                if hasattr(result, 'code'):
                    properties['code'] = result.code
                if hasattr(result, 'claim_number'):
                    properties['claim_number'] = result.claim_number
                if hasattr(result, 'holder_name'):
                    properties['holder_name'] = result.holder_name
                if hasattr(result, 'status'):
                    properties['status'] = result.status
                if hasattr(result, 'asset_type'):
                    properties['asset_type'] = result.asset_type
                if hasattr(result, 'confidence_score'):
                    properties['confidence_score'] = result.confidence_score
                
                features.append({
                    'type': 'Feature',
                    'id': str(result.id),
                    'geometry': geometry,
                    'properties': properties
                })
        
        return features
    
    def search_features(
        self,
        query: str,
        layers: List[str],
        limit: int = 10,
        db: Session = None
    ) -> Dict[str, Any]:
        \"\"\"
        Search for features by text across layers.
        
        Args:
            query: Search query
            layers: Layers to search
            limit: Maximum results per layer
            db: Database session
            
        Returns:
            Search results
        \"\"\"
        try:
            results = {}
            total_results = 0
            
            for layer_name in layers:
                layer_results = self._search_layer(
                    layer_name, query, limit, db
                )
                results[layer_name] = layer_results
                total_results += len(layer_results)
            
            return {
                'query': query,
                'layers': layers,
                'results': results,
                'total_results': total_results,
                'limit_per_layer': limit
            }
            
        except Exception as e:
            logger.error(f\"Search error: {e}\")
            raise
    
    def _search_layer(
        self,
        layer_name: str,
        query: str,
        limit: int,
        db: Session
    ) -> List[Dict[str, Any]]:
        \"\"\"
        Search within a specific layer.
        \"\"\"
        layer_map = {
            'states': State,
            'districts': District,
            'villages': Village,
            'fra_claims': FRAClaim,
            'detected_assets': DetectedAsset
        }
        
        if layer_name not in layer_map:
            return []
        
        model = layer_map[layer_name]
        
        # Build search query based on layer
        db_query = db.query(model.id)
        
        if layer_name in ['states', 'districts', 'villages']:
            db_query = db_query.add_columns(model.name)
            db_query = db_query.filter(model.name.ilike(f'%{query}%'))
        elif layer_name == 'fra_claims':
            db_query = db_query.add_columns(
                model.claim_number, model.holder_name
            )
            db_query = db_query.filter(
                model.claim_number.ilike(f'%{query}%') |
                model.holder_name.ilike(f'%{query}%')
            )
        elif layer_name == 'detected_assets':
            db_query = db_query.add_columns(model.asset_type)
            db_query = db_query.filter(
                model.asset_type.ilike(f'%{query}%')
            )
        
        db_query = db_query.limit(limit)
        results = db_query.all()
        
        # Convert to search results
        search_results = []
        for result in results:
            result_dict = {
                'id': str(result.id),
                'layer': layer_name
            }
            
            if hasattr(result, 'name'):
                result_dict['name'] = result.name
                result_dict['display_name'] = result.name
            if hasattr(result, 'claim_number'):
                result_dict['claim_number'] = result.claim_number
                result_dict['display_name'] = f\"{result.claim_number} - {result.holder_name if hasattr(result, 'holder_name') else ''}\"
            if hasattr(result, 'holder_name'):
                result_dict['holder_name'] = result.holder_name
            if hasattr(result, 'asset_type'):
                result_dict['asset_type'] = result.asset_type
                result_dict['display_name'] = result.asset_type
            
            search_results.append(result_dict)
        
        return search_results
    
    def get_layer_statistics(self, db: Session) -> Dict[str, Any]:
        \"\"\"
        Get statistics for all layers.
        \"\"\"
        try:
            stats = {}
            
            # States statistics
            states_count = db.query(State).count()
            stats['states'] = {
                'count': states_count,
                'total_area': 0  # Would need area calculation
            }
            
            # Districts statistics
            districts_count = db.query(District).count()
            stats['districts'] = {
                'count': districts_count,
                'total_area': 0
            }
            
            # Villages statistics
            villages_count = db.query(Village).count()
            total_population = db.query(func.sum(Village.population)).scalar() or 0
            total_tribal_population = db.query(func.sum(Village.tribal_population)).scalar() or 0
            
            stats['villages'] = {
                'count': villages_count,
                'total_population': total_population,
                'total_tribal_population': total_tribal_population,
                'tribal_percentage': (total_tribal_population / total_population * 100) if total_population else 0
            }
            
            # FRA Claims statistics
            fra_claims_count = db.query(FRAClaim).count()
            approved_claims = db.query(FRAClaim).filter(FRAClaim.status == 'APPROVED').count()
            total_area = db.query(func.sum(FRAClaim.area_hectares)).filter(
                FRAClaim.status == 'APPROVED'
            ).scalar() or 0
            
            # Claims by status
            status_counts = {}
            for status in ['PENDING', 'APPROVED', 'REJECTED', 'UNDER_REVIEW']:
                count = db.query(FRAClaim).filter(FRAClaim.status == status).count()
                status_counts[status] = count
            
            stats['fra_claims'] = {
                'count': fra_claims_count,
                'approved_count': approved_claims,
                'total_area': float(total_area),
                'by_status': status_counts
            }
            
            # Detected Assets statistics
            assets_count = db.query(DetectedAsset).count()
            high_confidence_assets = db.query(DetectedAsset).filter(
                DetectedAsset.confidence_score >= 0.8
            ).count()
            
            # Assets by type
            type_counts = {}
            for asset_type in ['AGRICULTURE', 'FOREST', 'WATER_BODY', 'SETTLEMENT', 'INFRASTRUCTURE']:
                count = db.query(DetectedAsset).filter(
                    DetectedAsset.asset_type == asset_type
                ).count()
                type_counts[asset_type] = count
            
            stats['detected_assets'] = {
                'count': assets_count,
                'high_confidence_count': high_confidence_assets,
                'by_type': type_counts
            }
            
            return stats
            
        except Exception as e:
            logger.error(f\"Error getting layer statistics: {e}\")
            raise


# Global spatial query service instance
spatial_query_service = SpatialQueryService()"