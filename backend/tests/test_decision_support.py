"""
Tests for decision support system and scheme convergence.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, date

from app.services.decision_support_service import DecisionSupportService
from app.services.scheme_convergence_service import SchemeConvergenceService
from app.models.fra_claim import FRAClaim
from app.models.scheme_eligibility import SchemeEligibility, GovernmentScheme


class TestDecisionSupportService:
    """Test decision support service functionality."""
    
    @pytest.fixture
    def decision_service(self, db_session):
        """Create decision support service instance."""
        return DecisionSupportService(db_session)
    
    @pytest.fixture
    def sample_claim_data(self):
        """Create sample FRA claim data for testing."""
        return {
            'claim_number': 'FRA_TEST_001',
            'holder_name': 'Test Holder',
            'village': 'Test Village',
            'district': 'Test District',
            'state': 'Odisha',
            'area_hectares': 5.2,
            'family_size': 4,
            'annual_income': 45000,
            'social_category': 'ST',
            'land_type': 'forest',
            'assets': {
                'crops': ['rice', 'vegetables'],
                'livestock': ['cattle', 'goats'],
                'water_sources': ['well', 'pond']
            }
        }
    
    def test_analyze_claim_eligibility(self, decision_service, sample_claim_data):
        """Test FRA claim eligibility analysis."""
        with patch.object(decision_service, '_get_eligibility_criteria') as mock_criteria:
            mock_criteria.return_value = {
                'min_residence_years': 3,
                'max_area_hectares': 4.0,
                'eligible_categories': ['ST', 'OTFD'],
                'required_documents': ['residence_proof', 'community_certificate']
            }
            
            eligibility = decision_service.analyze_claim_eligibility(sample_claim_data)
            
            assert 'eligible' in eligibility
            assert 'reasons' in eligibility
            assert 'recommendations' in eligibility
            assert 'confidence_score' in eligibility
            
            # Area exceeds limit, should be flagged
            assert 'area_exceeds_limit' in str(eligibility['reasons'])
    
    def test_recommend_government_schemes(self, decision_service, sample_claim_data):
        """Test government scheme recommendations."""
        with patch.object(decision_service, '_query_available_schemes') as mock_schemes:
            mock_schemes.return_value = [
                {
                    'scheme_id': 'MGNREGA',
                    'name': 'Mahatma Gandhi National Rural Employment Guarantee Act',
                    'category': 'employment',
                    'eligibility_criteria': {
                        'income_limit': 50000,
                        'social_categories': ['ST', 'SC', 'OBC'],
                        'rural_area': True
                    },
                    'benefits': 'Guaranteed 100 days of employment',
                    'application_process': 'Apply at local gram panchayat'
                },
                {
                    'scheme_id': 'PM_KISAN',
                    'name': 'PM Kisan Samman Nidhi',
                    'category': 'agriculture',
                    'eligibility_criteria': {
                        'landholding_limit': 2.0,
                        'farmer_category': 'small_marginal'
                    },
                    'benefits': 'Rs. 6000 per year',
                    'application_process': 'Online application'
                }
            ]
            
            recommendations = decision_service.recommend_schemes(sample_claim_data)
            
            assert len(recommendations) >= 1
            assert 'eligible_schemes' in recommendations
            assert 'priority_schemes' in recommendations
            
            # MGNREGA should be recommended for ST category
            eligible_scheme_ids = [s['scheme_id'] for s in recommendations['eligible_schemes']]
            assert 'MGNREGA' in eligible_scheme_ids
    
    def test_calculate_risk_assessment(self, decision_service, sample_claim_data):
        """Test risk assessment for FRA claims."""
        with patch.object(decision_service, '_get_historical_data') as mock_history:
            mock_history.return_value = {
                'similar_claims_approved': 75,
                'similar_claims_rejected': 25,
                'common_rejection_reasons': [
                    'insufficient_documentation',
                    'area_disputes',
                    'verification_issues'
                ]
            }
            
            risk_assessment = decision_service.calculate_risk_assessment(sample_claim_data)
            
            assert 'risk_level' in risk_assessment
            assert 'risk_factors' in risk_assessment
            assert 'mitigation_strategies' in risk_assessment
            assert 'approval_probability' in risk_assessment
            
            assert risk_assessment['risk_level'] in ['low', 'medium', 'high']
            assert 0 <= risk_assessment['approval_probability'] <= 1
    
    def test_generate_improvement_recommendations(self, decision_service, sample_claim_data):
        """Test generation of improvement recommendations."""
        mock_weaknesses = [
            'incomplete_boundary_survey',
            'missing_community_documents',
            'unclear_land_use_records'
        ]
        
        recommendations = decision_service.generate_improvement_recommendations(
            sample_claim_data, mock_weaknesses
        )
        
        assert 'priority_actions' in recommendations
        assert 'documentation_requirements' in recommendations
        assert 'timeline' in recommendations
        assert 'support_contacts' in recommendations
        
        assert len(recommendations['priority_actions']) >= len(mock_weaknesses)
    
    def test_analyze_livelihood_opportunities(self, decision_service, sample_claim_data):
        """Test livelihood opportunity analysis."""
        with patch.object(decision_service, '_get_market_data') as mock_market:
            mock_market.return_value = {
                'crop_prices': {
                    'rice': {'current': 25, 'trend': 'stable'},
                    'vegetables': {'current': 15, 'trend': 'increasing'}
                },
                'market_access': {
                    'nearest_market_km': 8,
                    'transportation_available': True
                }
            }
            
            opportunities = decision_service.analyze_livelihood_opportunities(sample_claim_data)
            
            assert 'agricultural_opportunities' in opportunities
            assert 'non_agricultural_opportunities' in opportunities
            assert 'skill_development_programs' in opportunities
            assert 'market_linkages' in opportunities
    
    def test_compare_similar_claims(self, decision_service, db_session, sample_claim_data):
        """Test comparison with similar approved claims."""
        # Create mock similar claims
        similar_claim1 = FRAClaim(
            claim_number="FRA_SIMILAR_001",
            holder_name="Similar Holder 1",
            district="Test District",
            state="Odisha",
            area_hectares=4.8,
            status="approved",
            social_category="ST"
        )
        
        similar_claim2 = FRAClaim(
            claim_number="FRA_SIMILAR_002", 
            holder_name="Similar Holder 2",
            district="Test District",
            state="Odisha",
            area_hectares=3.5,
            status="approved",
            social_category="ST"
        )
        
        db_session.add_all([similar_claim1, similar_claim2])
        db_session.commit()
        
        comparison = decision_service.compare_with_similar_claims(sample_claim_data)
        
        assert 'similar_claims' in comparison
        assert 'success_factors' in comparison
        assert 'differences' in comparison
        assert 'lessons_learned' in comparison
        
        assert len(comparison['similar_claims']) >= 2


class TestSchemeConvergenceService:
    """Test scheme convergence service functionality."""
    
    @pytest.fixture
    def convergence_service(self, db_session):
        """Create scheme convergence service instance."""
        return SchemeConvergenceService(db_session)
    
    @pytest.fixture
    def sample_household_data(self):
        """Create sample household data for testing."""
        return {
            'household_id': 'HH_TEST_001',
            'head_name': 'Test Head',
            'family_members': 5,
            'income_sources': ['agriculture', 'daily_labor'],
            'annual_income': 48000,
            'social_category': 'ST',
            'bpl_status': True,
            'assets': {
                'land_hectares': 2.5,
                'livestock_count': 8,
                'has_pucca_house': False,
                'has_toilet': True,
                'has_electricity': False
            },
            'location': {
                'state': 'Odisha',
                'district': 'Kalahandi',
                'block': 'Kesinga',
                'village': 'Test Village'
            }
        }
    
    def test_identify_eligible_schemes(self, convergence_service, sample_household_data):
        """Test identification of eligible government schemes."""
        with patch.object(convergence_service, '_load_scheme_database') as mock_db:
            mock_db.return_value = [
                {
                    'scheme_id': 'PM_AWAS',
                    'name': 'PM Awas Yojana - Gramin',
                    'category': 'housing',
                    'eligibility': {
                        'income_limit': 120000,
                        'house_status': 'kutcha',
                        'social_categories': ['ST', 'SC', 'OBC']
                    },
                    'benefits': 'Housing assistance up to Rs. 120,000',
                    'priority_score': 85
                },
                {
                    'scheme_id': 'UJJWALA',
                    'name': 'Pradhan Mantri Ujjwala Yojana',
                    'category': 'energy',
                    'eligibility': {
                        'bpl_required': True,
                        'gender': 'female_head'
                    },
                    'benefits': 'Free LPG connection',
                    'priority_score': 75
                }
            ]
            
            eligible_schemes = convergence_service.identify_eligible_schemes(sample_household_data)
            
            assert len(eligible_schemes) >= 1
            assert 'housing_schemes' in eligible_schemes
            assert 'energy_schemes' in eligible_schemes
            
            # PM Awas should be eligible for ST category without pucca house
            housing_schemes = eligible_schemes['housing_schemes']
            assert any(scheme['scheme_id'] == 'PM_AWAS' for scheme in housing_schemes)
    
    def test_create_convergence_plan(self, convergence_service, sample_household_data):
        """Test creation of scheme convergence plan."""
        mock_eligible_schemes = {
            'housing_schemes': [
                {'scheme_id': 'PM_AWAS', 'priority_score': 85, 'timeline_months': 6}
            ],
            'livelihood_schemes': [
                {'scheme_id': 'MGNREGA', 'priority_score': 90, 'timeline_months': 1}
            ],
            'financial_schemes': [
                {'scheme_id': 'SHG_LOAN', 'priority_score': 70, 'timeline_months': 3}
            ]
        }
        
        with patch.object(convergence_service, 'identify_eligible_schemes') as mock_identify:
            mock_identify.return_value = mock_eligible_schemes
            
            convergence_plan = convergence_service.create_convergence_plan(sample_household_data)
            
            assert 'phase_1_schemes' in convergence_plan
            assert 'phase_2_schemes' in convergence_plan
            assert 'phase_3_schemes' in convergence_plan
            assert 'total_benefits' in convergence_plan
            assert 'implementation_timeline' in convergence_plan
            
            # MGNREGA should be in phase 1 due to high priority and short timeline
            phase_1_ids = [s['scheme_id'] for s in convergence_plan['phase_1_schemes']]
            assert 'MGNREGA' in phase_1_ids
    
    def test_calculate_impact_assessment(self, convergence_service, sample_household_data):
        """Test impact assessment for scheme convergence."""
        mock_convergence_plan = {
            'phase_1_schemes': [
                {'scheme_id': 'MGNREGA', 'expected_benefit': 24000, 'category': 'livelihood'}
            ],
            'phase_2_schemes': [
                {'scheme_id': 'PM_AWAS', 'expected_benefit': 120000, 'category': 'housing'}
            ],
            'phase_3_schemes': [
                {'scheme_id': 'SHG_LOAN', 'expected_benefit': 50000, 'category': 'financial'}
            ]
        }
        
        impact = convergence_service.calculate_impact_assessment(
            sample_household_data, mock_convergence_plan
        )
        
        assert 'income_improvement' in impact
        assert 'asset_creation' in impact
        assert 'social_indicators' in impact
        assert 'risk_mitigation' in impact
        
        # Total benefit should be sum of all schemes
        expected_total = 24000 + 120000 + 50000
        assert impact['income_improvement']['total_monetary_benefit'] == expected_total
    
    def test_monitor_scheme_implementation(self, convergence_service, db_session):
        """Test monitoring of scheme implementation progress."""
        # Create sample scheme eligibility records
        eligibility1 = SchemeEligibility(
            household_id="HH_TEST_001",
            scheme_id="MGNREGA",
            eligibility_status="approved",
            application_date=date(2024, 1, 15),
            expected_benefit_amount=24000,
            implementation_status="in_progress"
        )
        
        eligibility2 = SchemeEligibility(
            household_id="HH_TEST_001",
            scheme_id="PM_AWAS",
            eligibility_status="pending",
            application_date=date(2024, 2, 1),
            expected_benefit_amount=120000,
            implementation_status="not_started"
        )
        
        db_session.add_all([eligibility1, eligibility2])
        db_session.commit()
        
        monitoring_report = convergence_service.monitor_implementation("HH_TEST_001")
        
        assert 'overall_progress' in monitoring_report
        assert 'scheme_wise_status' in monitoring_report
        assert 'delays_and_issues' in monitoring_report
        assert 'next_actions' in monitoring_report
        
        assert len(monitoring_report['scheme_wise_status']) == 2
    
    def test_identify_convergence_opportunities(self, convergence_service, sample_household_data):
        """Test identification of scheme convergence opportunities."""
        mock_active_schemes = [
            {'scheme_id': 'MGNREGA', 'category': 'livelihood', 'status': 'active'},
            {'scheme_id': 'SHG_LOAN', 'category': 'financial', 'status': 'active'}
        ]
        
        opportunities = convergence_service.identify_convergence_opportunities(
            sample_household_data, mock_active_schemes
        )
        
        assert 'synergistic_schemes' in opportunities
        assert 'complementary_benefits' in opportunities
        assert 'resource_optimization' in opportunities
        assert 'implementation_efficiencies' in opportunities
        
        # Should identify opportunities to combine livelihood and financial schemes
        assert len(opportunities['synergistic_schemes']) >= 1


class TestDecisionSupportAPI:
    """Test decision support API endpoints."""
    
    def test_analyze_claim_endpoint(self, client, auth_headers):
        """Test claim analysis API endpoint."""
        claim_data = {
            'claim_number': 'FRA_API_001',
            'holder_name': 'API Test Holder',
            'village': 'API Test Village',
            'district': 'Test District',
            'state': 'Odisha',
            'area_hectares': 3.5,
            'social_category': 'ST'
        }
        
        with patch('app.services.decision_support_service.DecisionSupportService.analyze_claim_eligibility') as mock_analyze:
            mock_analyze.return_value = {
                'eligible': True,
                'confidence_score': 0.85,
                'reasons': ['Meets all basic criteria'],
                'recommendations': ['Ensure proper documentation']
            }
            
            response = client.post("/api/decision-support/analyze-claim",
                                 json=claim_data,
                                 headers=auth_headers)
            
            assert response.status_code == 200
            result = response.json()
            assert 'analysis' in result
            assert 'eligible' in result['analysis']
    
    def test_recommend_schemes_endpoint(self, client, auth_headers):
        """Test scheme recommendation API endpoint."""
        household_data = {
            'household_id': 'HH_API_001',
            'family_size': 5,
            'annual_income': 45000,
            'social_category': 'ST',
            'assets': {'land_hectares': 2.0}
        }
        
        with patch('app.services.decision_support_service.DecisionSupportService.recommend_schemes') as mock_recommend:
            mock_recommend.return_value = {
                'eligible_schemes': [
                    {'scheme_id': 'MGNREGA', 'priority_score': 90},
                    {'scheme_id': 'PM_KISAN', 'priority_score': 75}
                ],
                'priority_schemes': ['MGNREGA']
            }
            
            response = client.post("/api/decision-support/recommend-schemes",
                                 json=household_data,
                                 headers=auth_headers)
            
            assert response.status_code == 200
            result = response.json()
            assert 'recommendations' in result
            assert 'eligible_schemes' in result['recommendations']
    
    def test_convergence_plan_endpoint(self, client, auth_headers):
        """Test convergence plan creation API endpoint."""
        plan_request = {
            'household_id': 'HH_CONV_001',
            'family_data': {
                'members': 4,
                'income': 40000,
                'category': 'ST'
            },
            'preferences': {
                'priority_areas': ['livelihood', 'housing'],
                'timeline_preference': 'medium'
            }
        }
        
        with patch('app.services.scheme_convergence_service.SchemeConvergenceService.create_convergence_plan') as mock_plan:
            mock_plan.return_value = {
                'phase_1_schemes': [{'scheme_id': 'MGNREGA'}],
                'phase_2_schemes': [{'scheme_id': 'PM_AWAS'}],
                'total_timeline_months': 12,
                'total_benefits': 150000
            }
            
            response = client.post("/api/decision-support/create-convergence-plan",
                                 json=plan_request,
                                 headers=auth_headers)
            
            assert response.status_code == 201
            result = response.json()
            assert 'convergence_plan' in result
            assert 'implementation_timeline' in result
    
    def test_monitoring_dashboard_endpoint(self, client, auth_headers):
        """Test monitoring dashboard API endpoint."""
        response = client.get("/api/decision-support/monitoring-dashboard",
                            headers=auth_headers)
        
        assert response.status_code == 200
        result = response.json()
        assert 'overall_statistics' in result
        assert 'recent_activities' in result
        assert 'pending_actions' in result


@pytest.mark.integration
class TestDecisionSupportIntegration:
    """Integration tests for decision support system."""
    
    def test_end_to_end_decision_workflow(self, client, auth_headers, db_session):
        """Test complete decision support workflow."""
        # 1. Create FRA claim
        claim_data = {
            'claim_number': 'FRA_WORKFLOW_001',
            'holder_name': 'Workflow Test Holder',
            'village': 'Workflow Village',
            'district': 'Test District',
            'state': 'Odisha',
            'area_hectares': 3.2,
            'social_category': 'ST',
            'family_size': 5,
            'annual_income': 42000
        }
        
        # 2. Analyze claim eligibility
        with patch('app.services.decision_support_service.DecisionSupportService.analyze_claim_eligibility') as mock_analyze:
            mock_analyze.return_value = {
                'eligible': True,
                'confidence_score': 0.88,
                'reasons': ['Meets area requirements', 'Valid social category'],
                'recommendations': ['Complete boundary survey', 'Collect community certificates']
            }
            
            analysis_response = client.post("/api/decision-support/analyze-claim",
                                          json=claim_data,
                                          headers=auth_headers)
            
            assert analysis_response.status_code == 200
            analysis_result = analysis_response.json()
            assert analysis_result['analysis']['eligible'] is True
            
            # 3. Get scheme recommendations
            household_data = {
                'household_id': 'HH_WORKFLOW_001',
                'family_size': claim_data['family_size'],
                'annual_income': claim_data['annual_income'],
                'social_category': claim_data['social_category']
            }
            
            with patch('app.services.decision_support_service.DecisionSupportService.recommend_schemes') as mock_recommend:
                mock_recommend.return_value = {
                    'eligible_schemes': [
                        {'scheme_id': 'MGNREGA', 'priority_score': 95, 'benefits': 'Employment guarantee'},
                        {'scheme_id': 'PM_KISAN', 'priority_score': 80, 'benefits': 'Rs. 6000/year'},
                        {'scheme_id': 'SHG_LOAN', 'priority_score': 75, 'benefits': 'Low interest loans'}
                    ],
                    'priority_schemes': ['MGNREGA', 'PM_KISAN']
                }
                
                schemes_response = client.post("/api/decision-support/recommend-schemes",
                                             json=household_data,
                                             headers=auth_headers)
                
                assert schemes_response.status_code == 200
                schemes_result = schemes_response.json()
                assert len(schemes_result['recommendations']['eligible_schemes']) == 3
                
                # 4. Create convergence plan
                plan_request = {
                    'household_id': household_data['household_id'],
                    'family_data': household_data,
                    'eligible_schemes': schemes_result['recommendations']['eligible_schemes']
                }
                
                with patch('app.services.scheme_convergence_service.SchemeConvergenceService.create_convergence_plan') as mock_plan:
                    mock_plan.return_value = {
                        'phase_1_schemes': [
                            {'scheme_id': 'MGNREGA', 'timeline_months': 1, 'expected_benefit': 30000}
                        ],
                        'phase_2_schemes': [
                            {'scheme_id': 'PM_KISAN', 'timeline_months': 3, 'expected_benefit': 6000}
                        ],
                        'phase_3_schemes': [
                            {'scheme_id': 'SHG_LOAN', 'timeline_months': 6, 'expected_benefit': 50000}
                        ],
                        'total_timeline_months': 12,
                        'total_benefits': 86000
                    }
                    
                    plan_response = client.post("/api/decision-support/create-convergence-plan",
                                              json=plan_request,
                                              headers=auth_headers)
                    
                    assert plan_response.status_code == 201
                    plan_result = plan_response.json()
                    convergence_plan = plan_result['convergence_plan']
                    
                    # Verify complete workflow
                    assert len(convergence_plan['phase_1_schemes']) == 1
                    assert len(convergence_plan['phase_2_schemes']) == 1
                    assert len(convergence_plan['phase_3_schemes']) == 1
                    assert convergence_plan['total_benefits'] == 86000
                    
                    # The workflow should provide actionable recommendations
                    assert analysis_result['analysis']['eligible'] is True
                    assert len(schemes_result['recommendations']['priority_schemes']) == 2
                    assert convergence_plan['total_timeline_months'] == 12