"""Phase 4 Component 8: DevOps Tests"""
import pytest
import json
from backend.services.devops_service import (
    DockerConfig, HealthChecker, CI_CD_Config,
    MonitoringConfig, DeploymentGuide, DeploymentConfig
)


class TestDeploymentConfig:
    """Test deployment config"""
    
    def test_default_config(self):
        config = DeploymentConfig()
        assert config.app_name == "debate-app"
        assert config.version == "1.0.0"
        assert config.port == 8000
    
    def test_custom_config(self):
        config = DeploymentConfig(
            environment="staging",
            debug=True,
            workers=2
        )
        assert config.environment == "staging"
        assert config.debug is True
        assert config.workers == 2


class TestDockerConfig:
    """Test Docker configuration"""
    
    def test_dockerfile(self):
        dockerfile = DockerConfig.get_dockerfile()
        assert "FROM python:3.11-slim" in dockerfile
        assert "uvicorn" in dockerfile
        assert "8000" in dockerfile
    
    def test_docker_compose(self):
        compose = DockerConfig.get_docker_compose()
        assert "postgres" in compose
        assert "redis" in compose
        assert "nginx" in compose
    
    def test_nginx_config(self):
        nginx = DockerConfig.get_nginx_config()
        assert "upstream backend" in nginx
        assert "proxy_pass" in nginx


class TestHealthChecker:
    """Test health checker"""
    
    @pytest.fixture
    def checker(self):
        return HealthChecker()
    
    @pytest.mark.asyncio
    async def test_check_health(self, checker):
        result = await checker.check_health()
        assert result.status == "healthy"
        assert "database" in result.components
        assert "api" in result.components
    
    @pytest.mark.asyncio
    async def test_get_metrics(self, checker):
        metrics = await checker.get_metrics()
        assert "uptime_seconds" in metrics
        assert "status" in metrics
        assert "requests_total" in metrics


class TestCI_CD_Config:
    """Test CI/CD configuration"""
    
    def test_github_actions(self):
        config = CI_CD_Config.get_github_actions()
        assert "name: CI/CD Pipeline" in config
        assert "pytest" in config
        assert "docker build" in config
    
    def test_gitlab_ci(self):
        config = CI_CD_Config.get_gitlab_ci()
        assert "stages:" in config
        assert "test" in config
        assert "deploy" in config


class TestMonitoringConfig:
    """Test monitoring configuration"""
    
    def test_prometheus_config(self):
        config = MonitoringConfig.get_prometheus_config()
        assert "scrape_interval" in config
        assert "debate-app" in config
    
    def test_grafana_dashboard(self):
        dashboard = MonitoringConfig.get_grafana_dashboard()
        assert "dashboard" in dashboard
        assert "panels" in dashboard["dashboard"]
        panels = dashboard["dashboard"]["panels"]
        assert len(panels) == 3


class TestDeploymentGuide:
    """Test deployment guide"""
    
    def test_get_deployment_steps(self):
        steps = DeploymentGuide.get_deployment_steps()
        assert len(steps) >= 7
        assert any("Clone repository" in step for step in steps)
        assert any("docker-compose up" in step for step in steps)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
