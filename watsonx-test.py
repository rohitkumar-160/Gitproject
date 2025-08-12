import os
import requests
import json

# WatsonX Configuration
API_KEY = os.getenv("WATSONX_API_KEY", "")  # Read API key from environment variable
DEPLOYMENT_ID = os.getenv("WATSONX_DEPLOYMENT_ID", "")  # Read deployment ID from environment variable
BASE_URL = os.getenv("WATSONX_BASE_URL", "https://jp-tok.ml.cloud.ibm.com/ml/v4/deployments")

class WatsonXTester:
    def __init__(self):
        self.api_key = API_KEY
        self.deployment_id = DEPLOYMENT_ID
        self.base_url = BASE_URL
        self.access_token = None
        self.authenticate()
    
    def authenticate(self):
        """Get access token from IBM Cloud"""
        try:
            token_response = requests.post(
                'https://iam.cloud.ibm.com/identity/token', 
                data={
                    "apikey": self.api_key, 
                    "grant_type": 'urn:ibm:params:oauth:grant-type:apikey'
                }
            )
            
            if token_response.status_code == 200:
                self.access_token = token_response.json()["access_token"]
                print("✅ Authentication successful")
                return True
            else:
                print(f"❌ Authentication failed: {token_response.status_code}")
                print(f"Response: {token_response.text}")
                return False
                
        except Exception as e:
            print(f"❌ Authentication error: {str(e)}")
            return False
    
    def test_connection(self):
        """Test basic connection to WatsonX deployment"""
        if not self.access_token:
            print("❌ No access token available")
            return False
        
        try:
            # Simple test payload
            test_payload = {
                "messages": [
                    {
                        "content": "Hello, are you working?",
                        "role": "user"
                    }
                ]
            }
            
            headers = {
                'Content-Type': 'application/json', 
                'Authorization': 'Bearer ' + self.access_token
            }
            
            url = f"{self.base_url}/{self.deployment_id}/ai_service_stream?version=2021-05-01"
            
            response = requests.post(url, json=test_payload, headers=headers)
            
            if response.status_code == 200:
                print("✅ Connection to deployment successful")
                try:
                    result = response.json()
                    print(f"Response preview: {str(result)[:200]}...")
                    return True
                except:
                    print(f"Response text: {response.text[:200]}...")
                    return True
            else:
                print(f"❌ Connection failed: {response.status_code}")
                print(f"Response: {response.text}")
                return False
                
        except Exception as e:
            print(f"❌ Connection test failed: {str(e)}")
            return False
    
    def test_text_generation(self, prompt="What is artificial intelligence?"):
        """Test text generation with WatsonX deployment"""
        if not self.access_token:
            print("❌ No access token available")
            return None
            
        try:
            payload = {
                "messages": [
                    {
                        "content": prompt,
                        "role": "user"
                    }
                ]
            }
            
            headers = {
                'Content-Type': 'application/json', 
                'Authorization': 'Bearer ' + self.access_token
            }
            
            url = f"{self.base_url}/{self.deployment_id}/ai_service_stream?version=2021-05-01"
            
            response = requests.post(url, json=payload, headers=headers)
            
            if response.status_code == 200:
                print(f"✅ Text generation successful")
                print(f"Prompt: {prompt}")
                
                try:
                    result = response.json()
                    print(f"Response: {result}")
                    return result
                except ValueError:
                    print(f"Response (text): {response.text}")
                    return response.text
            else:
                print(f"❌ Text generation failed: {response.status_code}")
                print(f"Response: {response.text}")
                return None
                
        except Exception as e:
            print(f"❌ Text generation error: {str(e)}")
            return None
    
    def test_with_context(self, question, context):
        """Test question answering with context"""
        prompt = f"""Based on the following context, please answer the question accurately and concisely.

Context: {context}

Question: {question}

Answer:"""
        
        return self.test_text_generation(prompt)
    
    def run_all_tests(self):
        """Run comprehensive tests"""
        print("🔍 Starting WatsonX deployment tests...\n")
        
        # Test 1: Authentication
        print("Test 1: Authentication")
        if not self.access_token:
            print("❌ Authentication failed, stopping tests")
            return False
        print()
        
        # Test 2: Connection
        print("Test 2: Connection Test")
        if not self.test_connection():
            print("❌ Connection failed, stopping tests")
            return False
        print()
        
        # Test 3: Basic text generation
        print("Test 3: Basic Text Generation")
        basic_response = self.test_text_generation("Hello! Can you help me?")
        print()
        
        # Test 4: Question answering with context
        print("Test 4: Question Answering with Context")
        context = """
        Java is a high-level, class-based, object-oriented programming language 
        that is designed to have as few implementation dependencies as possible. 
        It was developed by Sun Microsystems and is now owned by Oracle Corporation.
        Java applications are typically compiled to bytecode that can run on any 
        Java virtual machine (JVM) regardless of the underlying computer architecture.
        """
        question = "What is Java programming language?"
        
        context_response = self.test_with_context(question, context)
        print()
        
        # Test 5: Programming question
        print("Test 5: Programming Question")
        programming_response = self.test_text_generation("Explain what is machine learning in simple terms.")
        print()
        
        if basic_response or context_response or programming_response:
            print("✅ At least one test succeeded!")
            return True
        else:
            print("❌ All tests failed")
            return False

def generate_answer_watsonx(question, context=None):
    """Function to generate answers using WatsonX deployment (compatible with main app)"""
    try:
        # Get access token
        token_response = requests.post(
            'https://iam.cloud.ibm.com/identity/token', 
            data={
                "apikey": API_KEY, 
                "grant_type": 'urn:ibm:params:oauth:grant-type:apikey'
            }
        )
        
        if token_response.status_code != 200:
            raise Exception(f"Authentication failed: {token_response.status_code}")
        
        access_token = token_response.json()["access_token"]
        
        # Create prompt
        if context:
            prompt = f"""Based on the following context, please answer the question accurately and concisely.

Context: {context}

Question: {question}

Answer:"""
        else:
            prompt = question
        
        # Prepare payload
        payload = {
            "messages": [
                {
                    "content": prompt,
                    "role": "user"
                }
            ]
        }
        
        headers = {
            'Content-Type': 'application/json', 
            'Authorization': 'Bearer ' + access_token
        }
        
        url = f"{BASE_URL}/{DEPLOYMENT_ID}/ai_service_stream?version=2021-05-01"
        
        # Make request
        response = requests.post(url, json=payload, headers=headers)
        
        if response.status_code == 200:
            try:
                result = response.json()
                # Extract the actual answer from the response
                # You might need to adjust this based on your deployment's response format
                if isinstance(result, dict):
                    # Try to find the generated text in common response fields
                    if 'choices' in result and len(result['choices']) > 0:
                        return result['choices'][0].get('message', {}).get('content', str(result))
                    elif 'generated_text' in result:
                        return result['generated_text']
                    elif 'output' in result:
                        return result['output']
                    else:
                        return str(result)
                else:
                    return str(result)
            except ValueError:
                return response.text
        else:
            raise Exception(f"WatsonX API failed with status {response.status_code}: {response.text}")
            
    except Exception as e:
        print(f"WatsonX error: {str(e)}")
        raise Exception(f"WatsonX service unavailable: {str(e)}")

if __name__ == "__main__":
    # Check if API key is set
    if API_KEY == "your-watsonx-api-key-here":
        print("⚠️  Please set your WatsonX API key in the API_KEY variable")
        exit(1)
    
    # Run tests
    tester = WatsonXTester()
    tester.run_all_tests()