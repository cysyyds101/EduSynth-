import requests
import json
import re
from typing import Iterator, Union, List, Dict, Any
from config import config

class LLMService:
    def __init__(self):
        self.api_url = config.LLM_API_URL
        self.api_key = config.LLM_API_KEY
        self.model = config.LLM_MODEL

    def call_llm(self, prompt, system_prompt=None, temperature=0.7, max_tokens=4000, image_base64: str = None):
        print("开始调用 LLM")
        print(f"prompt 长度: {len(prompt)}")
        print(f"max_tokens: {max_tokens}")
        print(f"image_base64 存在: {bool(image_base64)}")
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        if image_base64:
            content = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}}
            ]
            messages.append({"role": "user", "content": content})
        else:
            messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        try:
            response = requests.post(
                f"{self.api_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=300
            )
            print("LLM 返回:", response.status_code)
            print("响应内容:", response.text[:500])
            response.raise_for_status()
            result = response.json()
            
            if 'choices' in result and len(result['choices']) > 0:
                choice = result['choices'][0]
                if 'message' in choice:
                    message = choice['message']
                    if isinstance(message, str):
                        content_match = re.search(r'content=(.*?)(?=; |$)', message)
                        if content_match:
                            return content_match.group(1)
                        else:
                            return message
                    elif isinstance(message, dict) and 'content' in message:
                        return message['content']
            raise Exception("API响应格式不正确")
        except requests.exceptions.Timeout:
            raise Exception("API请求超时，请检查网络连接或服务器状态")
        except requests.exceptions.ConnectionError:
            raise Exception("无法连接到LLM API服务器，请检查服务器地址和网络")
        except requests.exceptions.HTTPError as e:
            raise Exception(f"API请求失败: {str(e)}")
        except Exception as e:
            raise Exception(f"LLM调用异常: {str(e)}")

    def stream_llm(self, prompt, system_prompt=None, temperature=0.7, max_tokens=4000) -> Iterator[str]:
        print("开始流式调用 LLM")
        print(f"prompt 长度: {len(prompt)}")
        print(f"max_tokens: {max_tokens}")
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True
        }

        try:
            with requests.post(
                f"{self.api_url}/chat/completions",
                headers=headers,
                json=payload,
                stream=True,
                timeout=300
            ) as response:
                print("LLM 流式响应开始")
                response.raise_for_status()
                
                for line in response.iter_lines():
                    if line:
                        line_str = line.decode('utf-8').strip()
                        if line_str.startswith('data:'):
                            data_str = line_str[5:].strip()
                            if data_str == '[DONE]':
                                break
                            
                            try:
                                data = json.loads(data_str)
                                if 'choices' in data and len(data['choices']) > 0:
                                    delta = data['choices'][0].get('delta', {})
                                    content = delta.get('content', '')
                                    if content:
                                        yield content
                            except json.JSONDecodeError:
                                continue
            print("LLM 流式响应结束")
        except requests.exceptions.Timeout:
            raise Exception("API请求超时，请检查网络连接或服务器状态")
        except requests.exceptions.ConnectionError:
            raise Exception("无法连接到LLM API服务器，请检查服务器地址和网络")
        except requests.exceptions.HTTPError as e:
            raise Exception(f"API请求失败: {str(e)}")
        except Exception as e:
            raise Exception(f"LLM流式调用异常: {str(e)}")

llm_service = LLMService()
