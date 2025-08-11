import os
import json
import logging
from typing import List, Dict, Any, Optional
from openai import OpenAI
import numpy as np
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

class LLMService:
    """大模型服务，用于联网查询和知识库增强"""
    
    def __init__(self):
        """初始化大模型服务"""
        self.ark_api_key = '381fb370-0514-4b27-931e-6de4bf77fdd6'
        self.model = 'bot-20250328114349-fc2h4'
        self.client = None
        self.embedding_model = None
        
        # 初始化OpenAI客户端
        self.init_openai_client()
        
        # 初始化嵌入模型
        self.init_embedding_model()
    
    def init_openai_client(self):
        """初始化OpenAI客户端"""
        try:
            self.client = OpenAI(
                base_url="https://ark.cn-beijing.volces.com/api/v3/bots",
                api_key=self.ark_api_key
            )
            logger.info("OpenAI客户端初始化成功")
        except Exception as e:
            logger.error(f"OpenAI客户端初始化失败: {e}")
            raise
    
    def init_embedding_model(self):
        """初始化嵌入模型"""
        try:
            # 使用文档中提到的向量服务
            self.embedding_url = "http://intrest.llm.mediaforce.cn/llm/getTextEmbed"
            logger.info("向量服务初始化成功")
        except Exception as e:
            logger.error(f"向量服务初始化失败: {e}")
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
            # 构建查询提示词
            if product:
                query = f"请详细介绍品牌'{brand}'的产品'{product}'，包括产品特点、技术规格、市场定位、用户评价等信息。请提供准确、详细的信息。"
            else:
                query = f"请详细介绍品牌'{brand}'，包括品牌历史、主要产品线、市场地位、技术优势、用户口碑等信息。请提供准确、详细的信息。"
            
            # 调用大模型
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个专业的品牌和产品分析师，请提供准确、详细、客观的信息。"},
                    {"role": "user", "content": query}
                ],
                temperature=0.1,
                max_tokens=2000
            )
            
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
            logger.error(f"品牌知识增强失败: {brand}, {e}")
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
            query = f"请将品牌名称'{brand}'标准化为官方标准名称，只返回标准名称，不要其他内容。"
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是品牌名称标准化专家，请只返回标准化的品牌名称。"},
                    {"role": "user", "content": query}
                ],
                temperature=0.1,
                max_tokens=50
            )
            
            standardized_name = completion.choices[0].message.content.strip()
            logger.info(f"品牌名称标准化: {brand} -> {standardized_name}")
            return standardized_name
            
        except Exception as e:
            logger.error(f"品牌名称标准化失败: {brand}, {e}")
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
            query = f"请将产品名称'{product}'标准化为官方标准名称，只返回标准名称，不要其他内容。"
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是产品名称标准化专家，请只返回标准化的产品名称。"},
                    {"role": "user", "content": query}
                ],
                temperature=0.1,
                max_tokens=100
            )
            
            standardized_name = completion.choices[0].message.content.strip()
            logger.info(f"产品名称标准化: {product} -> {standardized_name}")
            return standardized_name
            
        except Exception as e:
            logger.error(f"产品名称标准化失败: {product}, {e}")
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
            query = f"请从以下文本中提取5-10个最重要的关键词，用逗号分隔：\n\n{text}"
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是关键词提取专家，请提取最相关的关键词。"},
                    {"role": "user", "content": query}
                ],
                temperature=0.1,
                max_tokens=200
            )
            
            keywords_text = completion.choices[0].message.content.strip()
            keywords = [kw.strip() for kw in keywords_text.split(',') if kw.strip()]
            
            logger.info(f"关键词提取成功: {len(keywords)} 个关键词")
            return keywords
            
        except Exception as e:
            logger.error(f"关键词提取失败: {e}")
            return []
    
    def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """
        分析文本情感
        
        Args:
            text: 输入文本
            
        Returns:
            情感分析结果
        """
        try:
            query = f"请分析以下文本的情感倾向，返回JSON格式：{{\"sentiment\": \"positive/negative/neutral\", \"confidence\": 0.95, \"reason\": \"分析原因\"}}\n\n文本：{text}"
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是情感分析专家，请返回JSON格式的分析结果。"},
                    {"role": "user", "content": query}
                ],
                temperature=0.2,
                max_tokens=300
            )
            
            response_text = completion.choices[0].message.content.strip()
            
            # 尝试解析JSON
            try:
                sentiment_result = json.loads(response_text)
                logger.info(f"情感分析成功: {sentiment_result.get('sentiment', 'unknown')}")
                return sentiment_result
            except json.JSONDecodeError:
                logger.warning(f"情感分析结果JSON解析失败: {response_text}")
                return {
                    "sentiment": "neutral",
                    "confidence": 0.5,
                    "reason": "解析失败"
                }
                
        except Exception as e:
            logger.error(f"情感分析失败: {e}")
            return {
                "sentiment": "neutral",
                "confidence": 0.0,
                "reason": f"分析失败: {str(e)}"
            }
    
    def _get_current_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()
