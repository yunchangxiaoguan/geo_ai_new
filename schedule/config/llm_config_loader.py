#!/usr/bin/env python3
"""
LLM配置加载器
用于加载和管理大模型服务相关配置
"""

import json
import os
import logging
from typing import Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class LLMConfigLoader:
    """LLM配置加载器"""
    
    def __init__(self, config_path: str = None, environment: str = "test"):
        """
        初始化配置加载器
        
        Args:
            config_path: 配置文件路径
            environment: 环境名称
        """
        self.environment = environment
        self.config_path = config_path or self._get_default_config_path()
        self.config = None
        self.load_config()
    
    def _get_default_config_path(self) -> str:
        """获取默认配置文件路径"""
        current_dir = Path(__file__).parent
        return str(current_dir / "llm_config.json")
    
    def load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        try:
            if not os.path.exists(self.config_path):
                logger.warning(f"配置文件不存在: {self.config_path}")
                self.config = self._get_default_config()
                return self.config
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
            
            logger.info(f"LLM配置加载成功: {self.config_path}")
            return self.config
            
        except Exception as e:
            logger.error(f"加载LLM配置失败: {e}")
            self.config = self._get_default_config()
            return self.config
    
    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            "openai": {
                "base_url": "https://ark.cn-beijing.volces.com/api/v3/bots",
                "api_key": "381fb370-0514-4b27-931e-6de4bf77fdd6",
                "model": "bot-20250328114349-fc2h4",
                "timeout": 30.0,
                "max_retries": 3
            },
            "embedding": {
                "url": "http://intrest.llm.mediaforce.cn/llm/getTextEmbed",
                "vector_size": 768,
                "timeout": 15.0
            },
            "token_monitor": {
                "url": "http://intrest.llm.mediaforce.cn/api/llm/token/monitor",
                "timeout": 10.0,
                "type": 42
            },
            "environment": {
                "test": {"log_level": "INFO"},
                "prod": {"log_level": "WARNING"}
            },
            "rate_limiting": {
                "requests_per_minute": 60,
                "requests_per_hour": 1000
            },
            "retry": {
                "max_attempts": 3,
                "backoff_factor": 2.0
            }
        }
    
    def get_openai_config(self) -> Dict[str, Any]:
        """获取OpenAI配置"""
        return self.config.get("openai", {})
    
    def get_embedding_config(self) -> Dict[str, Any]:
        """获取向量化服务配置"""
        return self.config.get("embedding", {})
    
    def get_token_monitor_config(self) -> Dict[str, Any]:
        """获取Token监控配置"""
        return self.config.get("token_monitor", {})
    
    def get_environment_config(self) -> Dict[str, Any]:
        """获取环境配置"""
        return self.config.get("environment", {}).get(self.environment, {})
    
    def get_rate_limiting_config(self) -> Dict[str, Any]:
        """获取频率限制配置"""
        return self.config.get("rate_limiting", {})
    
    def get_retry_config(self) -> Dict[str, Any]:
        """获取重试配置"""
        return self.config.get("retry", {})
    
    def get_config(self, section: str) -> Dict[str, Any]:
        """获取指定部分的配置"""
        return self.config.get(section, {})
    
    def reload_config(self) -> bool:
        """重新加载配置"""
        try:
            self.load_config()
            logger.info("LLM配置重新加载成功")
            return True
        except Exception as e:
            logger.error(f"重新加载LLM配置失败: {e}")
            return False
    
    def validate_config(self) -> bool:
        """验证配置"""
        try:
            required_sections = ["openai", "embedding", "token_monitor"]
            for section in required_sections:
                if section not in self.config:
                    logger.error(f"缺少必需的配置部分: {section}")
                    return False
            
            # 验证OpenAI配置
            openai_config = self.get_openai_config()
            required_openai_fields = ["base_url", "api_key", "model"]
            for field in required_openai_fields:
                if field not in openai_config:
                    logger.error(f"OpenAI配置缺少必需字段: {field}")
                    return False
            
            # 验证向量化配置
            embedding_config = self.get_embedding_config()
            if "url" not in embedding_config:
                logger.error("向量化配置缺少必需字段: url")
                return False
            
            # 验证Token监控配置
            token_monitor_config = self.get_token_monitor_config()
            if "url" not in token_monitor_config:
                logger.error("Token监控配置缺少必需字段: url")
                return False
            
            logger.info("LLM配置验证通过")
            return True
            
        except Exception as e:
            logger.error(f"配置验证失败: {e}")
            return False
    
    def get_api_key(self) -> str:
        """获取API密钥（支持环境变量覆盖）"""
        # 优先使用环境变量
        env_api_key = os.getenv("OPENAI_API_KEY")
        if env_api_key:
            return env_api_key
        
        # 使用配置文件中的API密钥
        return self.get_openai_config().get("api_key", "")
    
    def get_base_url(self) -> str:
        """获取基础URL（支持环境变量覆盖）"""
        # 优先使用环境变量
        env_base_url = os.getenv("OPENAI_BASE_URL")
        if env_base_url:
            return env_base_url
        
        # 使用配置文件中的基础URL
        return self.get_openai_config().get("base_url", "")

# 全局配置加载器实例
_llm_config_loader = None

def get_llm_config_loader(environment: str = "test") -> LLMConfigLoader:
    """获取LLM配置加载器实例"""
    global _llm_config_loader
    if _llm_config_loader is None or _llm_config_loader.environment != environment:
        _llm_config_loader = LLMConfigLoader(environment=environment)
    return _llm_config_loader

def get_openai_config(environment: str = "test") -> Dict[str, Any]:
    """获取OpenAI配置"""
    loader = get_llm_config_loader(environment)
    return loader.get_openai_config()

def get_embedding_config(environment: str = "test") -> Dict[str, Any]:
    """获取向量化服务配置"""
    loader = get_llm_config_loader(environment)
    return loader.get_embedding_config()

def get_token_monitor_config(environment: str = "test") -> Dict[str, Any]:
    """获取Token监控配置"""
    loader = get_llm_config_loader(environment)
    return loader.get_token_monitor_config()

def get_api_key(environment: str = "test") -> str:
    """获取API密钥"""
    loader = get_llm_config_loader(environment)
    return loader.get_api_key()

def get_base_url(environment: str = "test") -> str:
    """获取基础URL"""
    loader = get_llm_config_loader(environment)
    return loader.get_base_url()

def reload_llm_config(environment: str = "test") -> bool:
    """重新加载LLM配置"""
    loader = get_llm_config_loader(environment)
    return loader.reload_config()
