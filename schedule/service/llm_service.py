import os
import json
import logging
import requests
import uuid
from typing import List, Dict, Any, Optional
from openai import OpenAI

try:
    from ..config.prompt_loader import get_system_prompt, format_user_prompt, get_model_config
    from ..config.llm_config_loader import get_openai_config, get_embedding_config, get_token_monitor_config, get_api_key, get_base_url
except ImportError:
    from schedule.config.prompt_loader import get_system_prompt, format_user_prompt, get_model_config
    from schedule.config.llm_config_loader import get_openai_config, get_embedding_config, get_token_monitor_config, get_api_key, get_base_url

logger = logging.getLogger(__name__)

class LLMService:
    """大模型服务，用于联网查询和知识库增强"""
    
    def __init__(self, environment: str = "test"):
        """
        初始化大模型服务
        
        Args:
            environment: 环境名称（test/prod）
        """
        self.environment = environment
        self.client = None
        self.embedding_url = None
        self.token_monitor_url = None
        
        # 从配置文件加载配置
        self.openai_config = get_openai_config(environment)
        self.embedding_config = get_embedding_config(environment)
        self.token_monitor_config = get_token_monitor_config(environment)
        
        # 获取模型名称
        self.model = self.openai_config.get("model")
        
        # 初始化OpenAI客户端
        self.init_openai_client()
        
        # 初始化嵌入模型
        self.init_embedding_model()
        
        # 初始化Token监控
        self.init_token_monitor()
    
    def init_openai_client(self):
        """初始化OpenAI客户端"""
        try:
            # 从配置文件获取配置
            base_url = get_base_url(self.environment)
            api_key = get_api_key(self.environment)
            timeout = self.openai_config.get("timeout", 30.0)
            max_retries = self.openai_config.get("max_retries", 3)
            
            # 根据文档示例初始化OpenAI客户端
            self.client = OpenAI(
                base_url=base_url,
                api_key=api_key,
                timeout=timeout,
                max_retries=max_retries
            )
            logger.info(f"OpenAI客户端初始化成功 (环境: {self.environment}, base_url: {base_url}, model: {self.model})")
        except Exception as e:
            logger.error(f"OpenAI客户端初始化失败: {e}")
            # 尝试更简单的初始化方式
            try:
                self.client = OpenAI(
                    base_url=base_url,
                    api_key=api_key
                )
                logger.info(f"OpenAI客户端初始化成功（简化模式）(环境: {self.environment})")
            except Exception as e2:
                logger.error(f"OpenAI客户端初始化完全失败: {e2}")
                raise
    
    def init_embedding_model(self):
        """初始化嵌入模型"""
        try:
            # 从配置文件获取向量服务URL
            self.embedding_url = self.embedding_config.get("url")
            if not self.embedding_url:
                raise ValueError("向量服务URL未配置")
            
            logger.info(f"向量服务初始化成功 (环境: {self.environment})")
        except Exception as e:
            logger.error(f"向量服务初始化失败: {e}")
            raise
    
    def init_token_monitor(self):
        """初始化Token监控"""
        try:
            # 从配置文件获取Token监控URL
            self.token_monitor_url = self.token_monitor_config.get("url")
            if not self.token_monitor_url:
                raise ValueError("Token监控URL未配置")
            
            logger.info(f"Token监控初始化成功 (环境: {self.environment})")
        except Exception as e:
            logger.error(f"Token监控初始化失败: {e}")
            raise
    
    def get_text_embedding(self, text: str) -> List[float]:
        """
        获取文本的向量表示
        
        Args:
            text: 输入文本
            
        Returns:
            文本向量
        """
        try:
            import requests
            import json
            import uuid
            
            # 使用文档中的向量服务
            payload = json.dumps({
                "input": [
                    {
                        "id": str(uuid.uuid4()),
                        "title": "",
                        "content": text
                    }
                ]
            })
            
            headers = {
                'Content-Type': 'application/json',
                'Accept': '*/*',
                'Connection': 'keep-alive'
            }
            
            response = requests.post(self.embedding_url, headers=headers, data=payload)
            response.raise_for_status()
            
            result = response.json()
            if result and "content" in result:
                # 向量服务返回的是嵌套列表，需要提取第一个元素
                content = result["content"]
                if isinstance(content, list) and len(content) > 0:
                    # 返回768维向量
                    return content[0]
                else:
                    logger.error(f"向量服务返回格式错误: {content}")
                    return []
            else:
                logger.error(f"向量服务返回格式错误: {result}")
                return []
                
        except Exception as e:
            logger.error(f"获取文本向量失败: {e}")
            return []
    
    def enhance_brand_knowledge(self, brand: str, product: str = None) -> Dict[str, Any]:
        """
        通过大模型联网查询增强品牌知识
        
        Args:
            brand: 品牌名称
            product: 产品名称（可选）
            
        Returns:
            增强的品牌知识信息
        """
        try:
            # 使用配置文件中的提示词
            system_prompt = get_system_prompt("brand_enhancement")
            user_prompt = format_user_prompt("brand_enhancement", brand=brand, product=product)
            model_config = get_model_config("brand_enhancement")
            
            # 记录调用参数用于调试
            logger.debug(f"品牌知识增强调用参数: model={self.model}, temperature={model_config.get('temperature', 0.1)}, max_tokens={model_config.get('max_tokens', 2000)}")
            
            # 调用大模型
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=model_config.get("temperature", 0.1),
                max_tokens=model_config.get("max_tokens", 2000)
            )
            
            # 监控Token使用情况
            self._monitor_token_usage(completion)
            
            response_content = completion.choices[0].message.content
            
            # 解析响应内容
            enhanced_info = {
                "brand": brand,
                "product": product,
                "enhanced_content": response_content,
                "source": "llm_enhancement",
                "timestamp": self._get_current_timestamp()
            }
            
            logger.info(f"品牌知识增强成功: {brand}")
            return enhanced_info
            
        except Exception as e:
            logger.error(f"品牌知识增强失败: {brand}, Error code: {getattr(e, 'status_code', 'N/A')} - {e}")
            return {
                "brand": brand,
                "product": product,
                "enhanced_content": "",
                "source": "llm_enhancement",
                "error": str(e),
                "timestamp": self._get_current_timestamp()
            }
    
    def standardize_brand_name(self, brand: str) -> str:
        """
        标准化品牌名称
        
        Args:
            brand: 原始品牌名称
            
        Returns:
            标准化后的品牌名称
        """
        try:
            # 使用配置文件中的提示词
            system_prompt = get_system_prompt("brand_standardization")
            user_prompt = format_user_prompt("brand_standardization", brand=brand)
            model_config = get_model_config("brand_standardization")
            
            # 记录调用参数用于调试
            logger.debug(f"品牌标准化调用参数: model={self.model}, temperature={model_config.get('temperature', 0.1)}, max_tokens={model_config.get('max_tokens', 50)}")
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=model_config.get("temperature", 0.1),
                max_tokens=model_config.get("max_tokens", 50)
            )
            
            # 监控Token使用情况
            self._monitor_token_usage(completion)
            
            standardized_name = completion.choices[0].message.content.strip()
            logger.info(f"品牌名称标准化: {brand} -> {standardized_name}")
            return standardized_name
            
        except Exception as e:
            logger.error(f"品牌名称标准化失败: {brand}, Error code: {getattr(e, 'status_code', 'N/A')} - {e}")
            return brand
    
    def standardize_product_name(self, product: str) -> str:
        """
        标准化产品名称
        
        Args:
            product: 原始产品名称
            
        Returns:
            标准化后的产品名称
        """
        try:
            # 使用配置文件中的提示词
            system_prompt = get_system_prompt("product_standardization")
            user_prompt = format_user_prompt("product_standardization", product=product)
            model_config = get_model_config("product_standardization")
            
            # 记录调用参数用于调试
            logger.debug(f"产品标准化调用参数: model={self.model}, temperature={model_config.get('temperature', 0.1)}, max_tokens={model_config.get('max_tokens', 100)}")
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=model_config.get("temperature", 0.1),
                max_tokens=model_config.get("max_tokens", 100)
            )
            
            # 监控Token使用情况
            self._monitor_token_usage(completion)
            
            standardized_name = completion.choices[0].message.content.strip()
            logger.info(f"产品名称标准化: {product} -> {standardized_name}")
            return standardized_name
            
        except Exception as e:
            logger.error(f"产品名称标准化失败: {product}, Error code: {getattr(e, 'status_code', 'N/A')} - {e}")
            return product
    
    def extract_keywords(self, text: str) -> List[str]:
        """
        从文本中提取关键词
        
        Args:
            text: 输入文本
            
        Returns:
            关键词列表
        """
        try:
            # 使用配置文件中的提示词
            system_prompt = get_system_prompt("keyword_extraction")
            user_prompt = format_user_prompt("keyword_extraction", text=text)
            model_config = get_model_config("keyword_extraction")
            
            # 记录调用参数用于调试
            logger.debug(f"关键词提取调用参数: model={self.model}, temperature={model_config.get('temperature', 0.1)}, max_tokens={model_config.get('max_tokens', 200)}")
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=model_config.get("temperature", 0.1),
                max_tokens=model_config.get("max_tokens", 200)
            )
            
            # 监控Token使用情况
            self._monitor_token_usage(completion)
            
            keywords_text = completion.choices[0].message.content.strip()
            keywords = [kw.strip() for kw in keywords_text.split(',') if kw.strip()]
            
            logger.info(f"关键词提取成功: {len(keywords)} 个关键词")
            return keywords
            
        except Exception as e:
            logger.error(f"关键词提取失败: Error code: {getattr(e, 'status_code', 'N/A')} - {e}")
            return []
    

    
    def _get_current_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def _monitor_token_usage(self, completion) -> bool:
        """
        监控Token使用情况
        
        Args:
            completion: OpenAI API响应对象
            
        Returns:
            是否成功发送监控数据
        """
        try:
            # 从completion对象中提取使用信息
            usage = completion.usage
            
            # 检查usage是否存在
            if usage is None:
                logger.warning("Token使用信息为空，跳过监控")
                return False
            
            # 检查usage对象是否有必要的属性
            if not hasattr(usage, 'total_tokens') or not hasattr(usage, 'prompt_tokens') or not hasattr(usage, 'completion_tokens'):
                logger.warning("Token使用信息不完整，跳过监控")
                return False
            
            # 构建监控数据
            import time
            current_timestamp = int(time.time())
            
            monitor_data = {
                "type": self.token_monitor_config.get("type", 42),
                "content": {
                    "id": str(uuid.uuid4()),
                    "created": current_timestamp,
                    "model": self.model,
                    "object": "chat.completion",
                    "usage": {
                        "total_tokens": usage.total_tokens,
                        "total_characters": 0,
                        "prompt_tokens": usage.prompt_tokens,
                        "completion_tokens": usage.completion_tokens,
                        "prompt_tokens_details": {
                            "cached_tokens": 0  # 可以根据实际情况调整
                        }
                    },
                    "base_resp": {
                        "status_code": 0,
                        "status_msg": ""
                    }
                }
            }
            
            # 发送监控数据
            response = requests.post(
                self.token_monitor_url,
                data=json.dumps(monitor_data),
                headers={'Content-Type': 'application/json'},
                timeout=self.token_monitor_config.get("timeout", 10)
            )
            
            if response.status_code == 200:
                logger.info(f"Token使用监控成功: total_tokens={usage.total_tokens}, prompt_tokens={usage.prompt_tokens}, completion_tokens={usage.completion_tokens}")
                return True
            else:
                logger.warning(f"Token使用监控失败: status_code={response.status_code}, response={response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Token使用监控异常: {e}")
            return False
