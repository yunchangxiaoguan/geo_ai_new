#!/usr/bin/env python3
"""
提示词配置加载器
用于加载和管理大模型的提示词配置
"""

import json
import os
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class PromptLoader:
    """提示词配置加载器"""
    
    def __init__(self, config_path: str = None):
        """
        初始化提示词加载器
        
        Args:
            config_path: 配置文件路径，默认为 schedule/config/prompts.json
        """
        if config_path is None:
            # 获取当前文件所在目录
            current_dir = os.path.dirname(os.path.abspath(__file__))
            config_path = os.path.join(current_dir, "prompts.json")
        
        self.config_path = config_path
        self.config = None
        self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """
        加载配置文件
        
        Returns:
            配置字典
        """
        try:
            if not os.path.exists(self.config_path):
                logger.error(f"配置文件不存在: {self.config_path}")
                return {}
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = json.load(f)
            
            logger.info(f"提示词配置加载成功: {self.config_path}")
            return self.config
            
        except Exception as e:
            logger.error(f"加载提示词配置失败: {e}")
            return {}
    
    def get_system_prompt(self, task_name: str) -> str:
        """
        获取指定任务的system提示词
        
        Args:
            task_name: 任务名称
            
        Returns:
            system提示词
        """
        try:
            if not self.config:
                self.load_config()
            
            system_prompt = self.config.get("llm_prompts", {}).get(task_name, {}).get("system", "")
            if not system_prompt:
                logger.warning(f"未找到任务 '{task_name}' 的system提示词")
            
            return system_prompt
            
        except Exception as e:
            logger.error(f"获取system提示词失败: {e}")
            return ""
    
    def get_user_prompt_template(self, task_name: str) -> str:
        """
        获取指定任务的用户提示词模板
        
        Args:
            task_name: 任务名称
            
        Returns:
            用户提示词模板
        """
        try:
            if not self.config:
                self.load_config()
            
            template = self.config.get("user_prompts", {}).get(task_name, {}).get("template", "")
            if not template:
                logger.warning(f"未找到任务 '{task_name}' 的用户提示词模板")
            
            return template
            
        except Exception as e:
            logger.error(f"获取用户提示词模板失败: {e}")
            return ""
    
    def get_model_config(self, task_name: str) -> Dict[str, Any]:
        """
        获取指定任务的模型配置
        
        Args:
            task_name: 任务名称
            
        Returns:
            模型配置字典
        """
        try:
            if not self.config:
                self.load_config()
            
            model_config = self.config.get("model_config", {}).get(task_name, {})
            if not model_config:
                logger.warning(f"未找到任务 '{task_name}' 的模型配置")
            
            return model_config
            
        except Exception as e:
            logger.error(f"获取模型配置失败: {e}")
            return {}
    
    def format_user_prompt(self, task_name: str, **kwargs) -> str:
        """
        格式化用户提示词
        
        Args:
            task_name: 任务名称
            **kwargs: 格式化参数
            
        Returns:
            格式化后的用户提示词
        """
        try:
            template = self.get_user_prompt_template(task_name)
            if not template:
                return ""
            
            return template.format(**kwargs)
            
        except Exception as e:
            logger.error(f"格式化用户提示词失败: {e}")
            return ""
    
    def get_all_tasks(self) -> list:
        """
        获取所有可用的任务名称
        
        Returns:
            任务名称列表
        """
        try:
            if not self.config:
                self.load_config()
            
            return list(self.config.get("llm_prompts", {}).keys())
            
        except Exception as e:
            logger.error(f"获取任务列表失败: {e}")
            return []
    
    def reload_config(self) -> bool:
        """
        重新加载配置文件
        
        Returns:
            是否成功
        """
        try:
            self.config = None
            self.load_config()
            logger.info("提示词配置重新加载成功")
            return True
            
        except Exception as e:
            logger.error(f"重新加载提示词配置失败: {e}")
            return False
    
    def validate_config(self) -> bool:
        """
        验证配置文件的有效性
        
        Returns:
            是否有效
        """
        try:
            if not self.config:
                return False
            
            required_sections = ["llm_prompts", "user_prompts", "model_config"]
            for section in required_sections:
                if section not in self.config:
                    logger.error(f"配置文件缺少必要部分: {section}")
                    return False
            
            # 检查每个任务是否都有完整的配置
            tasks = self.config.get("llm_prompts", {}).keys()
            for task in tasks:
                if not self.get_system_prompt(task):
                    logger.error(f"任务 '{task}' 缺少system提示词")
                    return False
                
                if not self.get_user_prompt_template(task):
                    logger.error(f"任务 '{task}' 缺少用户提示词模板")
                    return False
                
                if not self.get_model_config(task):
                    logger.error(f"任务 '{task}' 缺少模型配置")
                    return False
            
            logger.info("提示词配置验证通过")
            return True
            
        except Exception as e:
            logger.error(f"验证提示词配置失败: {e}")
            return False


# 全局提示词加载器实例
_prompt_loader = None

def get_prompt_loader() -> PromptLoader:
    """
    获取全局提示词加载器实例
    
    Returns:
        提示词加载器实例
    """
    global _prompt_loader
    if _prompt_loader is None:
        _prompt_loader = PromptLoader()
    return _prompt_loader


def get_system_prompt(task_name: str) -> str:
    """
    获取指定任务的system提示词（便捷函数）
    
    Args:
        task_name: 任务名称
        
    Returns:
        system提示词
    """
    return get_prompt_loader().get_system_prompt(task_name)


def get_user_prompt_template(task_name: str) -> str:
    """
    获取指定任务的用户提示词模板（便捷函数）
    
    Args:
        task_name: 任务名称
        
    Returns:
        用户提示词模板
    """
    return get_prompt_loader().get_user_prompt_template(task_name)


def get_model_config(task_name: str) -> Dict[str, Any]:
    """
    获取指定任务的模型配置（便捷函数）
    
    Args:
        task_name: 任务名称
        
    Returns:
        模型配置字典
    """
    return get_prompt_loader().get_model_config(task_name)


def format_user_prompt(task_name: str, **kwargs) -> str:
    """
    格式化用户提示词（便捷函数）
    
    Args:
        task_name: 任务名称
        **kwargs: 格式化参数
        
    Returns:
        格式化后的用户提示词
    """
    return get_prompt_loader().format_user_prompt(task_name, **kwargs)


if __name__ == "__main__":
    # 测试提示词加载器
    loader = PromptLoader()
    
    print("🔍 提示词配置测试")
    print("=" * 50)
    
    # 测试配置加载
    print(f"✅ 配置加载: {'成功' if loader.config else '失败'}")
    
    # 测试配置验证
    print(f"✅ 配置验证: {'通过' if loader.validate_config() else '失败'}")
    
    # 测试获取任务列表
    tasks = loader.get_all_tasks()
    print(f"📋 可用任务: {', '.join(tasks)}")
    
    # 测试获取提示词
    for task in tasks:
        system_prompt = loader.get_system_prompt(task)
        user_template = loader.get_user_prompt_template(task)
        model_config = loader.get_model_config(task)
        
        print(f"\n🎯 任务: {task}")
        print(f"   System: {system_prompt[:50]}...")
        print(f"   Template: {user_template[:50]}...")
        print(f"   Config: {model_config}")
    
    print("\n" + "=" * 50)
    print("✅ 提示词加载器测试完成")
