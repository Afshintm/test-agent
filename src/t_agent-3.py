import json
import logging
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from langchain_openai import AzureChatOpenAI
from langchain.schema import HumanMessage, SystemMessage
from langchain.output_parsers import PydanticOutputParser
from langchain.prompts import PromptTemplate, ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser  # String output parser
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import os


load_dotenv()  # Load environment variables from .env file
#OPEN_AI_API_KEY = os.getenv("OPEN_AI_API_KEY")


# Define a function to read a JSON config file and return its contents as a dictionary.
def read_json_file_as_dictionary(json_file):
  """Reads a JSON config file and returns a dictionary."""
  with open(json_file, 'r') as f:
    return json.load(f)

# Define a function to read a JSON file and return its contents as json object
def read_json_file_as_json_object(json_file):
  """Reads a JSON file and returns its contents as a JSON object."""
  with open(json_file, 'r') as f:
    return json.load(f)

def read_js_files_and_return_as_string():
    """Reads all JavaScript files in the specified directory and returns their contents as a single string."""
    js_code = ""
    for root, dirs, files in os.walk("src"):
        for filename in files:
            if filename.endswith(".js"):
                with open(os.path.join(root, filename), 'r') as f:
                    js_code += f.read() + "\n"
    return js_code

def read_js_file_as_string(js_file):
  """Reads a JavaScript file and returns its contents as a string."""
  with open(js_file, 'r') as f:
    return f.read()

def write_json_file(filename, jsonObject):
    """Writes a JSON object to a file."""
    with open(filename, 'w') as f:
        json.dump(jsonObject, f, indent=2)


def retrieve_secrets(secret_name):
  secret_value = os.environ[secret_name]
  if not secret_value:
    print(f"{secret_name} is not found.")
    raise ValueError(f"Secret '{secret_name}' is not set or is empty.")
  return secret_value

config = {
    "azure_api_key": retrieve_secrets("AZURE_OPENAI_KEY"),
    "azure_endpoint": retrieve_secrets("AZURE_OPENAI_ENDPOINT"),
    "azure_model_name": retrieve_secrets("CHATGPT_MODEL"),
    "azure_api_version": retrieve_secrets("AZURE_OPENAI_APIVERSION"),
    "test_username": retrieve_secrets("TEST_USERNAME"),
    "test_password": retrieve_secrets("TEST_PASSWORD")
}

llm = AzureChatOpenAI(
            azure_endpoint=config["azure_endpoint"],
            api_key=config["azure_api_key"],
            api_version=config["azure_api_version"],
            azure_deployment=config["azure_model_name"]
            temperature=0,
            max_tokens=4096
        )

class AgentState(TypedDict):
    query: str  # The current user query
    url: str  # The current url to be tested
    login_url: Optional[str]  # The login URL if authentication is required
    analysis: Dict  # The analysis of the website in Dictionary format
    response: str  # The response of the test
    precision_score: float  # The precision score of the response
    groundedness_score: float  # The groundedness score of the response
    groundedness_loop_count: int  # Counter for groundedness refinement loops
    precision_loop_count: int  # Counter for precision refinement loops
    groundedness_check: bool
    loop_max_iter: int



def analyze_website(state: Dict) -> Dict:
    """Analyze website structure and generate test scenarios"""
    try:
        url = state['url']
        response = requests.get(url, timeout=10)
        # Basic analysis
        analysis = {
            'status_code': response.status_code,
            'response_time': response.elapsed.total_seconds(),
            'content_length': len(response.content),
            'has_forms': '<form' in response.text.lower(),
            'has_buttons': '<button' in response.text.lower(),
            'has_links': '<a href' in response.text.lower(),
            'has_images': '<img' in response.text.lower(),
        }

        system_message = """You are an expert web testing engineer specializing in comprehensive web application testing."""

        #analysis prompt for test generation
        user_message = """
        Analyze this website URL: {url}
        Status: {status_code}
        Content preview: {content_preview}...
        """

        analysis_prompt = ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("user", user_message)
        ])

        """Get AI response for test generation and analysis"""
        chain = analysis_prompt | llm | StrOutputParser()
        analysis = chain.invoke({"url": url, "status_code": response.status_code, "content_preview": response.text[:2000]})
        print("analysis", analysis)
        state["analysis"] = analysis
        return state
            
    except Exception as e:
        logger.error(f"analyze_website failed: {e}")
        return state


def create_workflow() -> StateGraph:
    """Creates the updated workflow for the AI Website Test agent."""
    workflow = StateGraph(AgentState)  # Complete the code to define the initial state of the agent

    # Add processing nodes
    workflow.add_node("analyze_website", analyze_website)         # Step 1: Analyze website. Complete with the function to analyze the website
    workflow.add_node("craft_response", craft_response)     # Step 2: Generate a response based on retrieved data. Complete with the function to craft a response
    
    # Main flow edges
    workflow.add_edge(START, "analyze_website")
    workflow.add_edge("analyze_website", "craft_response")  # craft the response.
    workflow.add_edge("craft_response", END)

    return workflow

#=========================== Defining the agentic tester tool ====================#

WORKFLOW_APP = create_workflow().compile()

@tool
def agentic_tester(query: str, url: str, login_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Runs the RAG-based agent with conversation history for context-aware responses.

    Args:
        query (str): The current user query.

    Returns:
        Dict[str, Any]: The updated state with the generated response and conversation history.
    """
    # Initialize state with necessary parameters
    # inputs = {
    #     "query": query,  # Current user query
    #     "url": url,  # url to be tested
    #     "login_url": login_url,  # login_url if its needed
    #     "response": "",  # Complete the code to define the AI-generated response
    #     "precision_score": 0.0,  # Complete the code to define the precision score of the response
    #     "groundedness_score": 0.0,  # Complete the code to define the groundedness score of the response
    #     "groundedness_loop_count": 3,  # Complete the code to define the counter for groundedness loops
    #     "precision_loop_count": 3,  # Complete the code to define the counter for precision loops
    #     "feedback": "",  # Complete the code to define the feedback
    #     "query_feedback": "",  # Complete the code to define the query feedback
    #     "loop_max_iter": 3  # Complete the code to define the maximum number of iterations for loops
    # }
    agent_state = AgentState(
        query=query,
        url=url,
        login_url=login_url,
        analysis={},
        response="",
        precision_score=0.0,
        groundedness_score=0.0,
        groundedness_loop_count=3,
        precision_loop_count=3,
        groundedness_check=False,
        loop_max_iter=3
    )

    output = WORKFLOW_APP.invoke(agent_state)

    return output


class TesterBot:

    def __init__(self):
        """
        Initialize the TesterBot class, setting up memory, the LLM client, tools, and the agent executor.
        """

        # Initialize a memory client to store and retrieve customer interactions
        self.memory = MemoryClient(api_key=MEM0_api_key)  # Complete the code to define the memory client API key

        # Initialize the Azure OpenAI client using the provided credentials
        self.client = AzureChatOpenAI(
            model_name= config["model_name"],  # Specify the model to use (e.g., GPT-4 optimized version)
            api_key= config["api_key"],  # API key for authentication
            azure_endpoint= config["azure_endpoint"],  # Endpoint URL for Azure OpenAI
            api_version= config["azure_api_version"],  # API version being used
            temperature= 0  # Controls randomness in responses; 0 ensures deterministic results
        )

        # Define tools available to the chatbot, such as web search
        tools = [agentic_tester]

        # Define the system prompt to set the behavior of the chatbot
        system_prompt = """You are a professional Web QA and Testing Engineer Agent, specializing in analysing a website, executing Behavior-Driven Development tests on the website based on the steps and provided context and get the results of those tests.
                           Your goal is to execute the test and provide the test result.
                           If the test is failing, provide accurate reasons for failing tests and provide the solution to fix the tests based on the analysis and provided context.
                           """

        # Build the prompt template for the agent
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),  # System instructions
            ("human", "{input}"),  # Placeholder for human input
            ("placeholder", "{agent_scratchpad}")  # Placeholder for intermediate reasoning steps
        ])

        # Create an agent capable of interacting with tools and executing tasks
        agent = create_tool_calling_agent(self.client, tools, prompt)

        # Wrap the agent in an executor to manage tool interactions and execution flow
        self.agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)
# TODO 
    def get_javascript_code_snippets(self) -> str:
        """
        Retrieve JavaScript code snippets for testing.

        Returns:
            str: JavaScript code snippets.
        """
        return """
        combine js files in a single js file and remove comments and whitespace and return the final js file as str

        """
        js_code = read_js_files()

    def handle_customer_query(self, query: str, url: str, login_url: Optional[str] = None) -> str:
        """
        Process a customer's query and provide a response.

        Args:
            query (str): Customer's query.

        Returns:
            str: response.
        """
        javascript_code_snippets = self.get_javascript_code_snippets()
        context = f"""
        In the context of testing website: {url}
        with the login URL: {login_url}
        Considering the following JavaScript code snippets with WebDriverIO and cucumber-framework that our test are running:

        ```
        {javascript_code_snippets}
        ```
        Execute the following BDD Tests on the website.
        The expected outcome is that the tests should pass successfully.
        If any test fails, the agent should provide accurate reasons for the failure and suggest a solution to fix the issue.        

        The BDD test scenarios are as follows:        
        {bdd_test_scenarios}
        
        """
        # Prepare a prompt combining past context and the current query
        prompt = f"""
        Context:
        {context}

        Current customer query: {query}

        Provide a helpful response that takes into account any relevant context.
        """

        # Generate a response using the agent
        response = self.agent_executor.invoke({"input": prompt})

        # Store the current interaction for future reference
        self.store_customer_interaction(
            user_id=user_id,
            message=query,
            response=response["output"],
            metadata={"type": "support_query"}
        )

        # Return the chatbot's response
        return response['output']

# Example usage
def main():

    agent_state = AgentState(
        url="https://www.uat.aws.cashrewards.com.au/Shop",
        login_url="https://www.uat.aws.cashrewards.com.au/account/login",
        analysis={},
        precision_score=0.0,
        groundedness_score=0.0,
        groundedness_loop_count=0,
        precision_loop_count=0,
        groundedness_check=False,
        loop_max_iter=5
    )
    # Initialize a WebSiteAnalyzer with the LangChain AI client
    website_analyzer = WebSiteAnalyzer(llm=llm)

    agent = AIWebTestingAgent(
        azure_endpoint=config["azure_endpoint"],
        api_key=config["azure_api_key"],
        api_version=config["azure_api_version"],
        deployment_name=config["azure_model_name"],
        username=config["test_username"],
        password=config["test_password"]
    )

    # Test a website
    result = agent.test_website(url="https://www.uat.aws.cashrewards.com.au/Shop",
        login_url="https://www.uat.aws.cashrewards.com.au/account/login")
    
    # Print results
    print(json.dumps(result, indent=2, default=str))

# Alternative initialization for environment variables

# Pydantic models for structured outputs
class TestScenario(BaseModel):
    test_name: str = Field(description="Name of the test")
    test_type: str = Field(description="Type of test: functionality, performance, accessibility, security")
    priority: str = Field(description="Priority level: high, medium, low")
    steps: List[str] = Field(description="Test execution steps")
    expected_outcome: str = Field(description="Expected test outcome")

class TestSuite(BaseModel):
    tests: List[TestScenario] = Field(description="List of generated test scenarios")

class IssueAnalysis(BaseModel):
    severity: str = Field(description="Issue severity: low, medium, high, critical")
    root_cause: str = Field(description="Root cause analysis")
    suggested_fix: str = Field(description="Detailed fix recommendation with code examples if applicable")
    prevention_strategy: str = Field(description="Strategy to prevent similar issues")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LangChainAIClient:
    """Azure OpenAI client using LangChain"""
    
    def __init__(self, azure_endpoint: str, api_key: str, api_version: str = "2024-02-15-preview", 
                 deployment_name: str = "gpt-4o"):
        self.llm = AzureChatOpenAI(
            azure_endpoint=azure_endpoint,
            api_key=api_key,
            api_version=api_version,
            azure_deployment=deployment_name,
            temperature=0,
            max_tokens=4096
        )
        
        # Setup parsers for structured outputs
        self.test_suite_parser = PydanticOutputParser(pydantic_object=TestSuite)
        self.issue_analysis_parser = PydanticOutputParser(pydantic_object=IssueAnalysis)
        
        # Setup prompts
        self.test_generation_prompt = PromptTemplate(
            template="""You are an expert web testing engineer. Analyze the following website and generate comprehensive test scenarios.

            Website URL: {url}
            Status Code: {status_code}
            Response Time: {response_time}s
            Content Analysis:
            - Has Forms: {has_forms}
            - Has Buttons: {has_buttons}
            - Has Links: {has_links}
            - Has Images: {has_images}

            Content Preview:
            {content_preview}

            Generate 5-7 comprehensive test scenarios covering:
            1. Functionality tests (forms, buttons, navigation, user interactions)
            2. Performance tests (load time, responsiveness, resource optimization)
            3. Accessibility tests (alt text, keyboard navigation, ARIA labels, color contrast)
            4. Security tests (XSS prevention, form validation, HTTPS, security headers)
            5. Mobile responsiveness tests
            6. SEO basics (meta tags, structured data)

            For each test, provide:
            - test_name: Clear, descriptive name
            - test_type: One of [functionality, performance, accessibility, security, mobile, seo]
            - priority: high, medium, or low
            - steps: Detailed steps to execute the test
            - expected_outcome: What should happen if the test passes

            {format_instructions}""",
            input_variables=["url", "status_code", "response_time", "has_forms", "has_buttons", 
                           "has_links", "has_images", "content_preview"],
            partial_variables={"format_instructions": self.test_suite_parser.get_format_instructions()}
        )
        
        self.issue_analysis_prompt = PromptTemplate(
            template="""You are an expert web developer and QA engineer. Analyze the following failed test and provide detailed recommendations.

            Test Information:
            - Test Name: {test_name}
            - Test Type: {test_type}
            - URL: {url}
            - Execution Time: {execution_time}s

            Issues Found:
            {issues}

            Test Details:
            {test_details}

            Provide a comprehensive analysis including:
            1. Severity assessment (critical/high/medium/low) based on impact to users and business
            2. Root cause analysis - what's causing this issue technically
            3. Detailed fix recommendations with specific code examples, configuration changes, or implementation steps
            4. Prevention strategy to avoid similar issues in the future

            Consider web standards, accessibility guidelines (WCAG), performance best practices, and security implications.

            {format_instructions}""",
            input_variables=["test_name", "test_type", "url", "execution_time", "issues", "test_details"],
            partial_variables={"format_instructions": self.issue_analysis_parser.get_format_instructions()}
        )
    
    def generate_tests(self, url: str, analysis: Dict) -> TestSuite:
        """Generate test suite using structured output"""
        try:
            prompt = self.test_generation_prompt.format(
                url=url,
                status_code=analysis.get('status_code', 'Unknown'),
                response_time=analysis.get('response_time', 0),
                has_forms=analysis.get('has_forms', False),
                has_buttons=analysis.get('has_buttons', False),
                has_links=analysis.get('has_links', False),
                has_images=analysis.get('has_images', False),
                content_preview=analysis.get('content_preview', '')
            )
            
            messages = [
                SystemMessage(content="You are an expert web testing engineer specializing in comprehensive web application testing."),
                HumanMessage(content=prompt)
            ]
            
            response = self.llm.invoke(messages)
            return self.test_suite_parser.parse(response.content)
            
        except Exception as e:
            logger.error(f"Test generation failed: {e}")
            # Return default test suite on error
            return TestSuite(tests=[
                TestScenario(
                    test_name="Basic Page Load Test",
                    test_type="functionality",
                    priority="high",
                    steps=["Navigate to URL", "Wait for page load", "Verify page title exists"],
                    expected_outcome="Page loads successfully with title"
                )
            ])
    
    def analyze_issue(self, test_result: 'TestResult') -> IssueAnalysis:
        """Analyze test failure and provide recommendations"""
        try:
            prompt = self.issue_analysis_prompt.format(
                test_name=test_result.test_name,
                test_type=test_result.details.get('test_type', 'unknown'),
                url=test_result.url,
                execution_time=test_result.execution_time,
                issues=json.dumps(test_result.details.get('issues', []), indent=2),
                test_details=json.dumps(test_result.details, indent=2)
            )
            
            messages = [
                SystemMessage(content="You are an expert web developer and QA engineer with deep knowledge of web standards, accessibility, performance, and security."),
                HumanMessage(content=prompt)
            ]
            
            response = self.llm.invoke(messages)
            return self.issue_analysis_parser.parse(response.content)
            
        except Exception as e:
            logger.error(f"Issue analysis failed: {e}")
            return IssueAnalysis(
                severity="medium",
                root_cause="Analysis failed - manual investigation required",
                suggested_fix="Please review the test details manually and consult web development best practices",
                prevention_strategy="Implement comprehensive testing procedures"
            )

@dataclass
class TestResult:
    test_name: str
    url: str
    status: str  # 'pass', 'fail', 'error'
    execution_time: float
    details: Dict
    screenshot_path: Optional[str] = None
    timestamp: str = datetime.now().isoformat()

@dataclass
class Issue:
    type: str
    severity: str  # 'low', 'medium', 'high', 'critical'
    description: str
    element: Optional[str] = None
    suggested_fix: Optional[str] = None

class WebTestGenerator:
    """Generates tests based on URL analysis and AI recommendations"""
    
    def __init__(self, ai_client):
        self.ai_client = ai_client
    
    def analyze_website(self, url: str) -> Dict:
        """Analyze website structure and generate test scenarios"""
        try:
            response = requests.get(url, timeout=10)
            
            # Basic analysis
            analysis = {
                'status_code': response.status_code,
                'response_time': response.elapsed.total_seconds(),
                'content_length': len(response.content),
                'has_forms': '<form' in response.text.lower(),
                'has_buttons': '<button' in response.text.lower(),
                'has_links': '<a href' in response.text.lower(),
                'has_images': '<img' in response.text.lower(),
            }

            # AI-powered analysis for test generation
            prompt = f"""
            Analyze this website URL: {url}
            Status: {response.status_code}
            Content preview: {response.text[:1000]}...
            
            Generate 5-7 comprehensive test scenarios including:
            1. Functionality tests (forms, buttons, navigation)
            2. Performance tests (load time, responsiveness)
            3. Accessibility tests (alt text, keyboard navigation)
            4. Security tests (basic XSS, form validation)
            5. Mobile responsiveness tests

            Return as pure JSON format without any additional text with test_name, test_type, priority, and steps.
            Ensure the tests cover all critical aspects of web application quality.
            Example output format is inside the triple back ticks:
                ```[
                    {{
                        "test_name": "Check form validation",
                        "test_type": "functionality",
                        "priority": "high",
                        "steps": ["Navigate to the form", "Submit without filling fields", "Verify error messages"]
                    }},
                    ...
                ]```
            """

            ai_response = self.get_ai_response(prompt)
            # print("AI Response:")
            # print(ai_response)
            
            # Parse the AI response and add to analysis
            try:
                # Use regex to extract JSON from markdown code blocks
                import re
                
                # Pattern to match content between ```json and ``` or just ``` blocks
                json_pattern = r'```(?:json)?\s*(.*?)\s*```'
                match = re.search(json_pattern, ai_response, re.DOTALL)
                
                if match:
                    json_content = match.group(1).strip()
                else:
                    # Fallback: try to find JSON array/object directly
                    json_content = ai_response.strip()

                # print(f"Extracted Test Scenarios JSON content: {json_content}")
                analysis['suggested_tests'] = json.loads(json_content)
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse AI response as JSON: {e}")
                print(f"Raw AI response: {ai_response}")
                analysis['suggested_tests'] = {"tests": []}
            
            return analysis
            
        except Exception as e:
            logger.error(f"Website analysis failed: {e}")
            return {'error': str(e)}
    
    def get_ai_response(self, prompt: str) -> str:
        """Get AI response for test generation and analysis"""
        try:
            # Use LangChain client for AI response
            messages = [
                SystemMessage(content="You are an expert web testing engineer specializing in comprehensive web application testing."),
                HumanMessage(content=prompt)
            ]
            
            # print(messages)
            response = self.ai_client.llm.invoke(messages)
            return response.content
        except Exception as e:
            logger.error(f"AI API call failed: {e}")
            return '{"tests": []}'

class WebTestExecutor:
    """Executes generated tests against web applications"""
    
    def __init__(self, username: str = None, password: str = None):
        self.driver = None
        self.username = username
        self.password = password
        self.is_authenticated = False
        self.setup_driver()
    
    def setup_driver(self):
        """Setup Selenium WebDriver"""
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--window-size=1920,1080')
        
        try:
            self.driver = webdriver.Chrome(options=options)
        except Exception as e:
            logger.error(f"WebDriver setup failed: {e}")

    def authenticate(self, login_url: str) -> bool:
        """Authenticate to the website and maintain session"""
        if not self.username or not self.password:
            logger.info("No credentials provided, skipping authentication")
            return True
            
        try:
            logger.info(f"Attempting to authenticate at {login_url}")
            self.driver.get(login_url)
            
            # Wait for page to load
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "form"))
            )
            
            # Find login form elements (common selectors)
            username_selectors = [
                "input[name='username']",
                "input[name='email']", 
                "input[type='email']",
                "input[id*='username']",
                "input[id*='email']",
                "input[placeholder*='username']",
                "input[placeholder*='email']"
            ]
            
            password_selectors = [
                "input[name='password']",
                "input[type='password']",
                "input[id*='password']"
            ]
            
            submit_selectors = [
                "button[type='submit']",
                "input[type='submit']",
                "button:contains('Login')",
                "button:contains('Sign In')",
                ".login-button",
                "#login-button"
            ]
            
            # Find username field
            username_field = None
            for selector in username_selectors:
                try:
                    username_field = self.driver.find_element(By.CSS_SELECTOR, selector)
                    break
                except:
                    continue
            
            if not username_field:
                logger.error("Could not find username/email field")
                return False
            
            # Find password field
            password_field = None
            for selector in password_selectors:
                try:
                    password_field = self.driver.find_element(By.CSS_SELECTOR, selector)
                    break
                except:
                    continue
            
            if not password_field:
                logger.error("Could not find password field")
                return False
            
            # Find submit button
            submit_button = None
            for selector in submit_selectors:
                try:
                    submit_button = self.driver.find_element(By.CSS_SELECTOR, selector)
                    break
                except:
                    continue
            
            if not submit_button:
                logger.error("Could not find submit button")
                return False
            
            # Fill in credentials
            username_field.clear()
            username_field.send_keys(self.username)
            
            password_field.clear()
            password_field.send_keys(self.password)
            
            # Submit form
            submit_button.click()
            
            # Wait for login to complete (check for URL change or specific element)
            WebDriverWait(self.driver, 10).until(
                lambda driver: driver.current_url != login_url
            )
            
            # Verify authentication success (look for common indicators)
            success_indicators = [
                "logout", "sign out", "dashboard", "profile", "account"
            ]
            
            page_text = self.driver.page_source.lower()
            auth_success = any(indicator in page_text for indicator in success_indicators)
            
            if auth_success:
                logger.info("Authentication successful")
                self.is_authenticated = True
                return True
            else:
                logger.warning("Authentication may have failed - no success indicators found")
                return False
                
        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            return False


    def run_test_suite(self, url: str, test_suite: TestSuite, login_url: str = None) -> List[TestResult]:
        """Execute all generated tests with authentication"""
        results = []
        
        # Authenticate if credentials are provided
        if login_url and self.username and self.password:
            if not self.authenticate(login_url):
                logger.error("Authentication failed, proceeding without authentication")
        
        for test in test_suite.tests:
            try:
                # Ensure we're still authenticated before each test
                if self.is_authenticated and login_url:
                    self._verify_authentication(login_url)
                
                result = self.execute_single_test(url, test.model_dump())
                results.append(result)
            except Exception as e:
                logger.error(f"Test execution failed for {test.test_name}: {e}")
                results.append(TestResult(
                    test_name=test.test_name,
                    url=url,
                    status='error',
                    execution_time=0,
                    details={'error': str(e), 'test_type': test.test_type}
                ))
        
        return results
    
    def _verify_authentication(self, login_url: str) -> bool:
        """Verify that authentication session is still valid"""
        try:
            current_url = self.driver.current_url
            page_text = self.driver.page_source.lower()
            
            # Check if we're on login page or session expired
            if login_url in current_url or "login" in page_text:
                logger.warning("Session may have expired, re-authenticating...")
                return self.authenticate(login_url)
            
            return True
        except Exception as e:
            logger.error(f"Authentication verification failed: {e}")
            return False


    def execute_single_test(self, url: str, test: Dict) -> TestResult:
        """Execute a single test case"""
        start_time = datetime.now().timestamp()
        test_name = test.get('test_name', 'Unnamed Test')
        
        try:
            if test.get('test_type') == 'performance':
                return  self.run_performance_test(url, test)
            elif test.get('test_type') == 'functionality':
                return  self.run_functionality_test(url, test)
            elif test.get('test_type') == 'accessibility':
                return  self.run_accessibility_test(url, test)
            elif test.get('test_type') == 'security':
                return  self.run_security_test(url, test)
            else:
                return  self.run_generic_test(url, test)
                
        except Exception as e:
            execution_time = datetime.now().timestamp() - start_time
            return TestResult(
                test_name=test_name,
                url=url,
                status='error',
                execution_time=execution_time,
                details={'error': str(e)}
            )
    
    def run_performance_test(self, url: str, test: Dict) -> TestResult:
        """Run performance-related tests"""
        start_time = datetime.now().timestamp()
        
        self.driver.get(url)
        
        # Measure page load time
        load_time = self.driver.execute_script(
            "return window.performance.timing.loadEventEnd - window.performance.timing.navigationStart"
        ) / 1000.0
        
        # Check for performance issues
        issues = []
        if load_time > 5.0:
            issues.append("Page load time exceeds 5 seconds")
        
        # Check resource loading
        resources = self.driver.execute_script("""
            return window.performance.getEntriesByType('resource').map(r => ({
                name: r.name,
                duration: r.duration,
                size: r.transferSize
            }));
        """)
        
        large_resources = [r for r in resources if r.get('size', 0) > 1024 * 1024]  # > 1MB
        if large_resources:
            issues.append(f"Found {len(large_resources)} large resources (>1MB)")
        
        execution_time = datetime.now().timestamp() - start_time
        status = 'pass' if not issues else 'fail'
        
        return TestResult(
            test_name=test['test_name'],
            url=url,
            status=status,
            execution_time=execution_time,
            details={
                'test_type': 'performance',
                'load_time': load_time,
                'resource_count': len(resources),
                'large_resources': len(large_resources),
                'issues': issues
            }
        )
    
    def run_functionality_test(self, url: str, test: Dict) -> TestResult:
        """Run functionality tests"""
        start_time = datetime.now().timestamp()
        logger.info(f"Running functionality test: {test['test_name']} on {url}")
        self.driver.get(url)
        issues = []
        
        # Test form functionality
        forms = self.driver.find_elements(By.TAG_NAME, 'form')
        logger.info(f"Found {len(forms)} forms on the page")
        for i, form in enumerate(forms[:3]):  # Limit to first 3 forms
            try:
                inputs = form.find_elements(By.TAG_NAME, 'input')
                if inputs and not any(inp.get_attribute('required') for inp in inputs):
                    issues.append(f"Form {i+1} has no required field validation")
            except Exception as e:
                issues.append(f"Form {i+1} analysis failed: {str(e)}")
        
        # Test navigation links
        links = self.driver.find_elements(By.TAG_NAME, 'a')
        broken_links = []
        for link in links[:10]:  # Check first 10 links
            href = link.get_attribute('href')
            if href and href.startswith('http'):
                try:
                    response = requests.head(href, timeout=5)
                    if response.status_code >= 400:
                        broken_links.append(href)
                except:
                    broken_links.append(href)
        
        if broken_links:
            issues.append(f"Found {len(broken_links)} potentially broken links")
        
        execution_time = datetime.now().timestamp() - start_time
        status = 'pass' if not issues else 'fail'
        
        result = TestResult(
            test_name=test['test_name'],
            url=url,
            status=status,
            execution_time=execution_time,
            details={
                'test_type': 'functionality',
                'forms_found': len(forms),
                'links_checked': min(10, len(links)),
                'broken_links': len(broken_links),
                'issues': issues
            }
        )
        
        # Take a screenshot if there are issues
        if issues:
            screenshot_path = f"./screenshots/{test['test_name'].replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            self.driver.save_screenshot(screenshot_path)
            result.screenshot_path = screenshot_path
        
        logger.info(f"Functionality test completed: {asdict(result)}")
        return result

        # return TestResult(
        #     test_name=test['test_name'],
        #     url=url,
        #     status=status,
        #     execution_time=execution_time,
        #     details={
        #         'test_type': 'functionality',
        #         'forms_found': len(forms),
        #         'links_checked': min(10, len(links)),
        #         'broken_links': len(broken_links),
        #         'issues': issues
        #     }
        # )
    
    def run_accessibility_test(self, url: str, test: Dict) -> TestResult:
        """Run accessibility tests"""
        start_time = datetime.now().timestamp()
        
        self.driver.get(url)
        issues = []
        
        # Check for alt text on images
        images = self.driver.find_elements(By.TAG_NAME, 'img')
        images_without_alt = [img for img in images if not img.get_attribute('alt')]
        if images_without_alt:
            issues.append(f"{len(images_without_alt)} images missing alt text")
        
        # Check for form labels
        inputs = self.driver.find_elements(By.TAG_NAME, 'input')
        unlabeled_inputs = []
        for inp in inputs:
            if inp.get_attribute('type') not in ['hidden', 'submit', 'button']:
                has_label = (inp.get_attribute('aria-label') or 
                           inp.get_attribute('aria-labelledby') or
                           self.driver.find_elements(By.XPATH, f"//label[@for='{inp.get_attribute('id')}']"))
                if not has_label:
                    unlabeled_inputs.append(inp)
        
        if unlabeled_inputs:
            issues.append(f"{len(unlabeled_inputs)} form inputs missing labels")
        
        execution_time = datetime.now().timestamp() - start_time
        status = 'pass' if not issues else 'fail'
        
        return TestResult(
            test_name=test['test_name'],
            url=url,
            status=status,
            execution_time=execution_time,
            details={
                'test_type': 'accessibility',
                'images_total': len(images),
                'images_without_alt': len(images_without_alt),
                'inputs_unlabeled': len(unlabeled_inputs),
                'issues': issues
            }
        )
    
    def run_security_test(self, url: str, test: Dict) -> TestResult:
        """Run basic security tests"""
        start_time = datetime.now().timestamp()
        
        response = requests.get(url)
        issues = []
        
        # Check security headers
        security_headers = [
            'Content-Security-Policy',
            'X-Frame-Options',
            'X-Content-Type-Options',
            'Strict-Transport-Security'
        ]
        
        missing_headers = [header for header in security_headers 
                         if header not in response.headers]
        
        if missing_headers:
            issues.append(f"Missing security headers: {', '.join(missing_headers)}")
        
        # Check for HTTPS
        if not url.startswith('https://'):
            issues.append("Website not using HTTPS")
        
        execution_time = datetime.now().timestamp() - start_time
        status = 'pass' if not issues else 'fail'
        
        return TestResult(
            test_name=test['test_name'],
            url=url,
            status=status,
            execution_time=execution_time,
            details={
                'test_type': 'security',
                'missing_security_headers': missing_headers,
                'uses_https': url.startswith('https://'),
                'issues': issues
            }
        )
    
    def run_generic_test(self, url: str, test: Dict) -> TestResult:
        """Run generic tests"""
        start_time = datetime.now().timestamp()
        
        self.driver.get(url)
        
        # Basic checks
        title = self.driver.title
        current_url = self.driver.current_url
        
        issues = []
        if not title:
            issues.append("Page has no title")
        if current_url != url:
            issues.append(f"URL redirect detected: {url} -> {current_url}")
        
        execution_time = datetime.now().timestamp() - start_time
        status = 'pass' if not issues else 'fail'
        
        return TestResult(
            test_name=test['test_name'],
            url=url,
            status=status,
            execution_time=execution_time,
            details={
                'test_type': 'generic',
                'title': title,
                'final_url': current_url,
                'issues': issues
            }
        )
    
    def cleanup(self):
        """Clean up resources"""
        if self.driver:
            self.driver.quit()

class IssueAnalyzer:
    """Analyzes test results and generates solutions"""
    
    def __init__(self, langchain_client: LangChainAIClient):
        self.langchain_client = langchain_client
    
    def analyze_results(self, results: List[TestResult]) -> List[Issue]:
        """Analyze test results and identify issues"""
        issues = []
        
        for result in results:
            if result.status in ['fail', 'error']:
                issue =  self.create_issue_from_result(result)
                if issue:
                    issues.append(issue)
        
        return issues
    
    def create_issue_from_result(self, result: TestResult) -> Optional[Issue]:
        """Create an issue object from a failed test result"""
        if not result.details.get('issues'):
            return None
        
        try:
            # Use LangChain for structured analysis
            analysis =  self.langchain_client.analyze_issue(result)
            
            return Issue(
                type=result.details.get('test_type', 'unknown'),
                severity=analysis.severity,
                description='; '.join(result.details['issues']),
                suggested_fix=f"{analysis.suggested_fix}\n\nPrevention: {analysis.prevention_strategy}"
            )
        except Exception as e:
            logger.error(f"Issue analysis failed: {e}")
            return Issue(
                type=result.details.get('test_type', 'unknown'),
                severity='medium',
                description='; '.join(result.details['issues']),
                suggested_fix="Automated analysis failed. Please review manually and consult web development best practices."
            )

class AIWebTestingAgent:
    """Main agent orchestrating the testing process"""
    
    def __init__(self, azure_endpoint: str, api_key: str, api_version: str = "2024-02-15-preview", 
                 deployment_name: str = "gpt-4o", username: str = None, password: str = None):
        """
        Initialize the AI Web Testing Agent with Azure OpenAI configuration
        
        Args:
            azure_endpoint: Your Azure OpenAI endpoint (e.g., https://your-resource.openai.azure.com/)
            api_key: Your Azure OpenAI API key
            api_version: API version (default: "2024-02-15-preview")
            deployment_name: Your GPT-4o deployment name
        """
        # Initialize LangChain client for Azure OpenAI
        self.langchain_client = LangChainAIClient(
            azure_endpoint=azure_endpoint,
            api_key=api_key,
            api_version=api_version,
            deployment_name=deployment_name
        )
        # self.authenticator = Authenticate(self.langchain_client)
        self.test_generator = WebTestGenerator(self.langchain_client)
        self.test_executor = WebTestExecutor()
        self.issue_analyzer = IssueAnalyzer(self.langchain_client)
    
    def test_website(self, url: str, login_url: str = None) -> Dict:
        """Complete testing workflow with optional authentication"""
        logger.info(f"Starting comprehensive test of {url}")
        
        try:

            # Step 1: Analyze website and generate tests
            # logger.info("Analyzing website...")
            # analysis = self.test_generator.analyze_website(url)
            # print("Analysis result:")
            # print(analysis)

            # if 'error' in analysis:
            #     return {'error': analysis['error']}
            
            analysis = read_json_file_as_json_object("analysis-3.json")
            logger.info(f"Website analysis completed: {analysis}")

            # Step 2: Use LangChain to generate structured test suite
            logger.info("Generating structured test suite with LangChain...")
            test_suite = self.langchain_client.generate_tests(url, analysis)
            
            logger.info(f"Generated {len(test_suite.tests)} tests")
            # print("Test suite:")
            # print(json.dumps(test_suite.dict(), indent=2, default=str))

            
            # Step 3: Execute tests
            logger.info("Executing tests...")
            results = self.test_executor.run_test_suite(url, test_suite, login_url)
            
            # Step 4: Analyze results and generate solutions
            logger.info("Analyzing results...")
            issues = self.issue_analyzer.analyze_results(results)
            
            print(f"Issues found: {issues}")
            # Step 5: Generate comprehensive report
            report = self.generate_report(url, analysis, results, issues)
            
            # logger.info(f"Testing completed. Found {len(issues)} issues")
            # report = {}
            return report
            
        except Exception as e:
            logger.error(f"Testing workflow failed: {e}")
            return {'error': str(e)}
        finally:
            self.test_executor.cleanup()
    
    def generate_report(self, url: str, analysis: Dict, results: List[TestResult], issues: List[Issue]) -> Dict:
        """Generate comprehensive test report"""
        passed_tests = [r for r in results if r.status == 'pass']
        failed_tests = [r for r in results if r.status == 'fail']
        error_tests = [r for r in results if r.status == 'error']
        
        return {
            'url': url,
            'timestamp': datetime.now().isoformat(),
            'summary': {
                'total_tests': len(results),
                'passed': len(passed_tests),
                'failed': len(failed_tests),
                'errors': len(error_tests),
                'issues_found': len(issues),
                'overall_score': (len(passed_tests) / len(results) * 100) if results else 0
            },
            'website_analysis': analysis,
            'test_results': [asdict(result) for result in results],
            'issues': [asdict(issue) for issue in issues],
            'recommendations': self.generate_recommendations(issues)
        }
    
    def generate_recommendations(self, issues: List[Issue]) -> List[str]:
        """Generate prioritized recommendations"""
        critical_issues = [i for i in issues if i.severity == 'critical']
        high_issues = [i for i in issues if i.severity == 'high']
        
        recommendations = []
        
        if critical_issues:
            recommendations.append(f"🚨 Address {len(critical_issues)} critical issues immediately")
        
        if high_issues:
            recommendations.append(f"⚠️ Fix {len(high_issues)} high-priority issues soon")
        
        # Add specific recommendations based on issue types
        issue_types = {}
        for issue in issues:
            issue_types[issue.type] = issue_types.get(issue.type, 0) + 1
        
        if 'performance' in issue_types:
            recommendations.append("🚀 Optimize page performance and loading times")
        
        if 'accessibility' in issue_types:
            recommendations.append("♿ Improve accessibility compliance")
        
        if 'security' in issue_types:
            recommendations.append("🔒 Strengthen security measures")
        
        return recommendations


if __name__ == "__main__":
    main()
