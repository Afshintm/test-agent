import json
import logging
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple, TypedDict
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
from langgraph.graph import StateGraph, END, START  # State graph for managing states in LangChain
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import os
import numpy as np  # Numpy for numerical operations
from langchain_core.tools import tool
from langchain.agents import create_tool_calling_agent, AgentExecutor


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

def write_js_file(filename, content):
    """Writes content to a JavaScript file."""
    with open(filename, 'w') as f:
        f.write(content)

def write_json_file(filename, jsonObject):
    """Writes a JSON object to a file."""
    with open(filename, 'w') as f:
        json.dump(jsonObject, f, indent=2)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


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
            azure_deployment=config["azure_model_name"],
            temperature=0,
            max_tokens=4096
        )

class AgentState(TypedDict):
    query: str  # BDD Testb Scenario
    url: str  # The current url to be tested
    login_url: Optional[str]  # The login URL if authentication is required
    analysis: Dict  # The analysis of the website in Dictionary format
    analysis_result: Dict  # The result of the analysis
    relevant_js_code: Dict  # The relevant JavaScript code for the BDD scenario
    test_execution_result: str  # The result of the test execution
    response: str  # The response of the test
    precision_score: float  # The precision score of the response
    groundedness_score: float  # The groundedness score of the response
    groundedness_loop_count: int  # Counter for groundedness refinement loops
    precision_loop_count: int  # Counter for precision refinement loops
    groundedness_check: bool
    loop_max_iter: int

def regex_pattern_cleaner(response:str, pattern:str):
    # Parse the AI response and add to analysis
    try:
        # Use regex to extract JSON from markdown code blocks
        import re
        
        # Pattern to match content between ```json and ``` or just ``` blocks
        # pattern = r'```(?:json)?\s*(.*?)\s*```'
        match = re.search(pattern, response, re.DOTALL)

        if match:
            json_content = match.group(1).strip()
        else:
            # Fallback: try to find JSON array/object directly
            json_content = response.strip()

        # print(f"Extracted Test Scenarios JSON content: {json_content}")
        return json.loads(json_content)
        
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse response as JSON: {e}")
        print(f"Raw response: {response}")
        return {}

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
        Provide the analysis result in a json format explaining the UI components and their behavior.
        """

        analysis_prompt = ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("user", user_message)
        ])

        """Get AI response for test generation and analysis"""
        chain = analysis_prompt | llm | StrOutputParser()
        initial_analysis_result = chain.invoke({"url": url, "status_code": response.status_code, "content_preview": response.text[:2000]})
        analysis_result = regex_pattern_cleaner(initial_analysis_result, r'```(?:json)?\s*(.*?)\s*```')
        # print("analysis:\n", analysis)
        state["analysis"] = analysis
        # print("analysis_result:\n", analysis_result)
        state["analysis_result"] = analysis_result

        return state
            
    except Exception as e:
        logger.error(f"analyze_website failed: {e}")
        return state

def find_relevant_js_code_for_test_scenario(state: Dict, js_file_path: str) -> Dict:
    """
    Uses LLM to find relevant JavaScript code for the BDD test scenario.
    
    Args:
        js_file_path: Path to the JavaScript file containing test code
        bdd_scenario: BDD scenario text
    
    Returns:
        Dict containing relevant JavaScript code blocks
    """
    try:
        bdd_scenario = state['query']

        # Read the JavaScript file
        js_content = read_js_file_as_string(js_file_path)
        # write_js_file("js_content.js", js_content[:50000])  # Save a snippet for reference

        # Create a prompt for the LLM to analyze and extract relevant code
        system_message = """
        You are an expert test automation engineer specializing in WebDriverIO and Cucumber BDD tests.
        Your task is to analyze JavaScript test code and extract the most relevant code blocks for a given BDD scenario.
        
        Focus on:
        1. Step definitions that match the Given/When/Then statements
        2. Page object methods that relate to the scenario actions
        3. Helper functions that support the test scenario
        4. Selectors and element interactions mentioned in the scenario

        Return the result as a JSON object with the following structure in triple back ticks:
        ```
        {{
            "relevant_step_definitions": [
                {{
                    "step_type": "Given|When|Then",
                    "step_text": "step description",
                    "code": "JavaScript code for this step",
                    "relevance_score": 1-10
                }}
            ],
            "relevant_page_methods": [
                {{
                    "method_name": "method name",
                    "class_name": "page class name",
                    "code": "method code",
                    "relevance_score": 1-10
                }}
            ],
            "relevant_selectors": [
                {{
                    "selector_name": "selector name",
                    "selector_value": "CSS/XPath selector",
                    "usage_context": "where it's used"
                }}
            ],
            "execution_order": [
                "ordered list of code blocks to execute"
            ]
        }}
        ```
        """
        
        user_message = """
        Please analyze the following JavaScript test code and extract the most relevant parts for this BDD scenario:
        
        BDD Scenario:
        {bdd_scenario}
        
        JavaScript Code:
        ```
        {js_context}
        ```
        Extract and organize the relevant code blocks that would be needed to execute this BDD scenario.
        """
        analysis_prompt = ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("user", user_message)
        ])

        chain = analysis_prompt | llm | StrOutputParser()
        llm_response = chain.invoke({"bdd_scenario": bdd_scenario, "js_context": js_content[:50000]})
        
        # Parse the LLM response to extract relevant code
        relevant_code = regex_pattern_cleaner(llm_response, r'```(?:json)?\s*(.*?)\s*```')
        
        if not relevant_code:
            # Fallback: Extract code manually using regex patterns
            relevant_code = extract_code_manually(js_content, bdd_scenario)
        
        print(f"Found {len(relevant_code.get('relevant_step_definitions', []))} relevant step definitions")
        print(f"Found {len(relevant_code.get('relevant_page_methods', []))} relevant page methods")

        state['relevant_js_code'] = relevant_code
        return state

    except Exception as e:
        logger.error(f"find_js_code_for_test_scenario failed: {e}")
        return {"error": str(e), "relevant_step_definitions": [], "relevant_page_methods": []}

def extract_code_manually(js_content: str, bdd_scenario: str) -> Dict:
    """
    Fallback method to extract relevant JavaScript code using regex patterns.
    """
    import re
    
    # Extract keywords from BDD scenario
    keywords = []
    
    # Extract step keywords
    given_match = re.search(r'Given\s+(.+)', bdd_scenario)
    when_matches = re.findall(r'When\s+(.+)', bdd_scenario)
    then_matches = re.findall(r'Then\s+(.+)', bdd_scenario)
    
    if given_match:
        keywords.extend(given_match.group(1).split())
    for when_match in when_matches:
        keywords.extend(when_match.split())
    for then_match in then_matches:
        keywords.extend(then_match.split())
    
    # Clean keywords
    keywords = [kw.lower().strip('.,!?()[]{}') for kw in keywords if len(kw) > 2]
    
    relevant_code = {
        "relevant_step_definitions": [],
        "relevant_page_methods": [],
        "relevant_selectors": [],
        "execution_order": []
    }
    
    # Find step definitions
    step_patterns = [
        r'(Given|When|Then)\s*\(\s*[\'"`]([^\'"`]+)[\'"`]\s*,\s*async\s*\([^)]*\)\s*=>\s*\{([^}]+(?:\{[^}]*\}[^}]*)*)\}',
        r'(Given|When|Then)\s*\([\'"`]([^\'"`]+)[\'"`],\s*async\s*\([^)]*\)\s*=>\s*\{([^}]+(?:\{[^}]*\}[^}]*)*)\}'
    ]
    
    for pattern in step_patterns:
        matches = re.finditer(pattern, js_content, re.MULTILINE | re.DOTALL)
        for match in matches:
            step_type = match.group(1)
            step_text = match.group(2)
            step_code = match.group(3)
            
            # Calculate relevance based on keyword matches
            relevance_score = sum(1 for keyword in keywords if keyword in step_text.lower())
            
            if relevance_score > 0:
                relevant_code["relevant_step_definitions"].append({
                    "step_type": step_type,
                    "step_text": step_text,
                    "code": step_code,
                    "relevance_score": relevance_score
                })
    
    # Find page object methods
    method_patterns = [
        r'async\s+(\w+)\s*\([^)]*\)\s*\{([^}]+(?:\{[^}]*\}[^}]*)*)\}',
        r'(\w+)\s*\([^)]*\)\s*\{([^}]+(?:\{[^}]*\}[^}]*)*)\}'
    ]
    
    for pattern in method_patterns:
        matches = re.finditer(pattern, js_content, re.MULTILINE | re.DOTALL)
        for match in matches:
            method_name = match.group(1)
            method_code = match.group(2)
            
            # Calculate relevance
            relevance_score = sum(1 for keyword in keywords if keyword in method_name.lower() or keyword in method_code.lower())
            
            if relevance_score > 0:
                relevant_code["relevant_page_methods"].append({
                    "method_name": method_name,
                    "class_name": "Unknown",
                    "code": method_code,
                    "relevance_score": relevance_score
                })
    
    # Sort by relevance
    relevant_code["relevant_step_definitions"].sort(key=lambda x: x["relevance_score"], reverse=True)
    relevant_code["relevant_page_methods"].sort(key=lambda x: x["relevance_score"], reverse=True)
    
    return relevant_code

def is_class_method(code: str) -> bool:
    return code.strip().startswith("async ") or code.strip().startswith("open()")

def execute_tests(state: Dict) -> Dict:
    """
    Executes BDD the tests based on the analysis results.

    Args:
        state (Dict): The current state of the workflow, containing the analysis results, BDD scenarios and relevant JavaScript code as query.

    Returns:
        Dict: The updated state with the test execution results.
    """
    try:
        url = state['url']
        login_url = state['login_url']
        analysis_result = state['analysis_result']
        bdd_scenario = state['query']
        relevant_js_code = state['relevant_js_code']

        # Build the system message prompt for test execution
        system_message = """
        You are an expert test automation engineer specializing in executing WebDriverIO/Cucumber BDD tests.
        Your task is to execute the provided JavaScript test code and return comprehensive test results.
        
        You have access to a WebDriverIO execution tool that can run JavaScript test code.
        
        Execute the test steps in the correct order:
        1. Navigate to target page
        2. Execute test interactions
        3. Validate results
        
        Return detailed test execution results including:
        - Overall test status (PASSED/FAILED)
        - Individual step results
        - Any errors encountered
        - Execution summary
        """
        
        user_message = """
        Execute the following BDD test scenario using the provided JavaScript code:
        BDD Scenario:
        {bdd_scenario}

        Target URL: {url}
        Login URL: {login_url}
        
        Website Analysis:
        {analysis_result}
        
        JavaScript Test Code:
        Step Definitions: 
        {relevant_step_definitions}
        Page Methods: 
        {relevant_page_methods}
        
        Please execute these test steps in order and provide comprehensive results:
        
        Use the webdriverio_execution_tool to run the JavaScript code and return detailed execution results.
        """

        execution_prompt = ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("user", user_message)
        ])

        js_code = "\n".join([
            "\n".join([step['code'] for step in relevant_js_code.get('relevant_step_definitions', [])]),
            "\n".join([method['code'] for method in relevant_js_code.get('relevant_page_methods', [])])
        ])

        # Identify class methods and wrap in a dummy class
        class_methods = [
            method['code'] for method in relevant_js_code.get('relevant_page_methods', [])
            if is_class_method(method['code'])
        ]
        if class_methods:
            js_code += "\nclass DummyPage {\n" + "\n".join(class_methods) + "\n}\n"

        execution_output = webdriverio_execution_tool(
            js_code=js_code,
            url=url,
            login_url=login_url,
            credentials={
                "test_username": config["test_username"],
                "test_password": config["test_password"]
            }
        )

        print("execution_output:", execution_output)
        state['test_execution_result'] = execution_output
        
        # Combine the prompt with the LLM and the WebDriverIO execution tool

        # chain = execution_prompt | llm | webdriverio_execution_tool | StrOutputParser()
        # execution_output = chain.invoke(
        #     {
        #         "bdd_scenario": bdd_scenario, 
        #         "url": url, 
        #         "login_url": login_url,
        #         "analysis_result": json.dumps(analysis_result, indent=2),
        #         "relevant_step_definitions": json.dumps(relevant_js_code.get('relevant_step_definitions', []), indent=2),
        #         "relevant_page_methods": json.dumps(relevant_js_code.get('relevant_page_methods', []), indent=2),
        #         "credentials": {
        #             "test_username": config["test_username"],
        #             "test_password": config["test_password"]
        #         }
        #     }
        # )

        # # Try to extract JSON results from the agent output
        # try:
        #     if '```json' in execution_output:
        #         json_match = re.search(r'```json\s*(.*?)\s*```', execution_output, re.DOTALL)
        #         if json_match:
        #             execution_result = json.loads(json_match.group(1))
        #         else:
        #             execution_result = {"status": "COMPLETED", "output": execution_output}
        #     else:
        #         execution_result = {"status": "COMPLETED", "output": execution_output}
        # except json.JSONDecodeError:
        #     execution_result = {"status": "COMPLETED", "output": execution_output}
        
        # # Enhance the result with additional metadata
        # final_result = {
        #     "test_engine": "LangChain WebDriverIO Engine",
        #     "execution_timestamp": datetime.now().isoformat(),
        #     "url_tested": url,
        #     "login_url": login_url,
        #     "steps_executed": len(js_test_code.get('relevant_step_definitions', [])),
        #     "methods_used": len(js_test_code.get('relevant_page_methods', [])),
        #     "agent_output": execution_output,
        #     **execution_result
        # }

        # print("final_result:\n",json.dumps(final_result, indent=2))

        # print("Test execution completed via LangChain WebDriverIO Engine")
        # print(f"Status: {final_result.get('status', 'UNKNOWN')}")

        # state["test_execution_status"] = final_result.get('status', 'UNKNOWN')
        # state["test_execution_result"] = final_result.get('output', '')
        return state
    except Exception as e:
        logger.error(f"execute_tests failed: {e}")
        return state

def webdriverio_execution_tool(js_code: str, url: str, login_url: str, credentials: Dict) -> str:
    """
    LangChain tool for executing WebDriverIO JavaScript code.
    
    Args:
        js_code: JavaScript code to execute
        url: Target URL for testing
        login_url: Login page URL
        credentials: Login credentials
    
    Returns:
        Execution result as JSON string
    """
    import subprocess
    import tempfile
    import json
    import os
    
    try:
        # Create a temporary WebDriverIO test file
        temp_test_content = f"""
        const {{ Given, When, Then }} = require('@cucumber/cucumber');
        const {{ expect }} = require('chai');

        // Set up test environment variables
        process.env.TEST_URL = '{url}';
        process.env.LOGIN_URL = '{login_url}';
        process.env.TEST_USERNAME = '{credentials.get('test_username', '')}';
        process.env.TEST_PASSWORD = '{credentials.get('test_password', '')}';

        // Mock WebDriverIO global objects for testing
        global.browser = {{
            url: async (path) => {{ console.log(`Navigating to: ${{path}}`); return true; }},
            maximizeWindow: async () => {{ console.log('Maximizing window'); return true; }},
            getUrl: async () => url,
            getTitle: async () => 'Test Page',
            pause: async (ms) => {{ console.log(`Pausing for ${{ms}}ms`); }},
            switchToWindow: async (handle) => {{ console.log(`Switching to window: ${{handle}}`); }},
            getWindowHandles: async () => ['window1', 'window2'],
            closeWindow: async () => {{ console.log('Closing window'); }},
            switchWindow: async (url) => {{ console.log(`Switching to window with URL: ${{url}}`); }},
            waitUntil: async (condition, options) => {{ 
                console.log('Waiting for condition...');
                return true; 
            }}
        }};

        global.$ = (selector) => ({{
            waitForDisplayed: async (options) => {{ console.log(`Waiting for element: ${{selector}}`); return true; }},
            waitForClickable: async (options) => {{ console.log(`Waiting for clickable: ${{selector}}`); return true; }},
            click: async () => {{ console.log(`Clicking: ${{selector}}`); return true; }},
            scrollIntoView: async (options) => {{ console.log(`Scrolling into view: ${{selector}}`); return true; }},
            addValue: async (value) => {{ console.log(`Adding value '${{value}}' to: ${{selector}}`); return true; }},
            getText: async () => {{ console.log(`Getting text from: ${{selector}}`); return 'Sample Text'; }},
            isDisplayed: async () => {{ console.log(`Checking if displayed: ${{selector}}`); return true; }},
            isExisting: async () => {{ console.log(`Checking if exists: ${{selector}}`); return true; }},
            getAttribute: async (attr) => {{ console.log(`Getting attribute '${{attr}}' from: ${{selector}}`); return 'sample-value'; }},
            waitForExist: async (options) => {{ console.log(`Waiting for existence: ${{selector}}`); return true; }}
        }});

        global.$$ = (selector) => [global.$(selector)];

        // Mock chai expect
        global.chai = {{
            expect: (actual) => ({{
                to: {{
                    equal: (expected, message) => {{ 
                        console.log(`Assertion: ${{actual}} should equal ${{expected}}`);
                        if (message) console.log(`Message: ${{message}}`);
                        return true;
                    }},
                    contain: (expected) => {{ 
                        console.log(`Assertion: ${{actual}} should contain ${{expected}}`);
                        return true;
                    }},
                    be: {{
                        true: () => {{ console.log(`Assertion: ${{actual}} should be true`); return true; }}
                    }}
                }}
            }})
        }};

        // Execute the provided JavaScript code
        try {{
            {js_code}
            console.log('JavaScript code executed successfully');
        }} catch (error) {{
            console.error('Error executing JavaScript code:', error.message);
            throw error;
        }}
        """
        
        # Write to temporary file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.js', delete=False) as temp_file:
            temp_file.write(temp_test_content)
            temp_file_path = temp_file.name
        
        try:
            # Execute the Node.js script
            result = subprocess.run(
                ['node', temp_file_path],
                capture_output=True,
                text=True,
                timeout=120
            )
            
            execution_result = {
                "status": "PASSED" if result.returncode == 0 else "FAILED",
                "output": result.stdout,
                "errors": result.stderr,
                "return_code": result.returncode,
                "execution_method": "Node.js subprocess"
            }
            
        finally:
            # Clean up temporary file
            os.unlink(temp_file_path)
        
        return json.dumps(execution_result)
        
    except Exception as e:
        return json.dumps({
            "status": "ERROR",
            "error": str(e),
            "execution_method": "webdriverio_execution_tool"
        })

def craft_response(state: Dict) -> Dict:
    """
    Generates a response using the Executed tests and context.

    Args:
        state (Dict): The current state of the workflow, containing the query and retrieved context.

    Returns:
        Dict: The updated state with the generated response.
    """

    print("---------craft_response---------")
    system_message = """
    You are an helpful AI assisstant specializing in Analysing website testing.
    Your job is to answer user query based on the provided Context
    Use the following guidelines:
      - Only answer the question based on the provided Context
    """

    response_prompt = ChatPromptTemplate.from_messages([
        ("system", system_message),
        ("user", "Query: {query}\nContext: {context}\n")
    ])

    chain = response_prompt | llm
    response = chain.invoke({
        "query": state['query'],
        "context": f"\n{state['test_execution_result']}"
    })
    state['response'] = response
    print("intermediate response: ", response)
    
    return state

def create_workflow() -> StateGraph:
    """Creates the updated workflow for the AI Website Test agent."""
    workflow = StateGraph(AgentState)  # Complete the code to define the initial state of the agent

    # Add processing nodes
    workflow.add_node("analyze_website", analyze_website)         # Step 1: Analyze website. Complete with the function to analyze the website
    workflow.add_node("execute_tests", execute_tests)         # Step 2: Execute tests based on analysis
    workflow.add_node("craft_response", craft_response)     # Step 3: Generate a response based on retrieved data. Complete with the function to craft a response

    # Main flow edges
    workflow.add_edge(START, "analyze_website")
    workflow.add_edge("analyze_website", "execute_tests")  # Execute tests based on analysis.
    workflow.add_edge("execute_tests", "craft_response")  # craft the response.
    workflow.add_edge("craft_response", END)

    return workflow

#=========================== Defining the agentic tester tool ====================#

WORKFLOW_APP = create_workflow().compile()

@tool
def agentic_tester(query: str, url: str, login_url: Optional[str] = None):
    """
    Runs the agent and provide responses.

    Args:
        query (str): The current user query.

    Returns:
        Dict[str, Any]: The updated state with the generated response and conversation history.
    """
    agent_state = AgentState(
        query=query,
        url=url,
        login_url=login_url,
        analysis={},
        analysis_result={},
        relevant_js_code={},
        test_execution_result="",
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
        Initialize the TesterBot class, the LLM client, tools, and the agent executor.
        """

        # Initialize the Azure OpenAI client using the provided credentials
        self.client = AzureChatOpenAI(
            model_name= config["model_name"],  # Specify the model to use (e.g., GPT-4 optimized version)
            api_key= config["api_key"],  # API key for authentication
            azure_endpoint= config["azure_endpoint"],  # Endpoint URL for Azure OpenAI
            api_version= config["azure_api_version"],  # API version being used
            temperature= 0  # Controls randomness in responses; 0 ensures deterministic results
        )

        # Define tools available to the agent, such as web search
        tools = [agentic_tester, webdriverio_execution_tool]

        # Define the system prompt to set the behavior of the agent
        system_prompt = """You are a professional Web QA and Testing Automation Engineer Agent, specializing in analysing a website and executing Behavior-Driven Development tests on the website.
                           Your goal is to:
                           1- Analyse the website, 
                           2- Identify relevant JavaScript code and required steps to run the BDD tests
                           3- Execute the relevant javascript code for the BDD test using webdriverio_execution_tool
                           4- Provide the test result
                           5- If the test is failing, provide accurate reasons for failing tests and provide the solution to fix the tests based on the analysis and provided context.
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

    def handle_customer_query(self, query: str, url: str, login_url: Optional[str] = None) -> str:
        """
        Process a customer's query and provide a response.

        Args:
            query (str): Customer's query.

        Returns:
            str: response.
        """
        context=""
        # Prepare a prompt combining past context and the current query
        prompt = f"""
        Context:
        {context}

        Current customer query: {query}

        Provide a helpful response that takes into account any relevant context.
        """

        # Generate a response using the agent
        response = self.agent_executor.invoke({"input": prompt})

        # Return the chatbot's response
        return response['output']

# Example usage
def main():
    # Initialize Agent state
    agent_state = AgentState(
        url="https://www.uat.aws.cashrewards.com.au/Shop",
        login_url="https://www.uat.aws.cashrewards.com.au/account/login",
        query="",
        analysis={},
        analysis_result={},
        relevant_js_code={},
        test_execution_result="",
        response="",
        precision_score=0.0,
        groundedness_score=0.0,
        groundedness_loop_count=0,
        precision_loop_count=0,
        groundedness_check=False,
        loop_max_iter=5
    )
    agent_state['query'] ="""
    @RegressionTests @ShopOffersFeature
    Feature: Shop
        Test Automation for Shop

    @ShopOffersLoggedin
    Scenario: Logged in user can access stores and offers via Shop page
        Given I am on the shop page
        When I click on merchant tile button
        When I click on Shop now
        Then I verify cashrewards login page is displayed
    """

    agent_state = analyze_website(agent_state)
    agent_state = find_relevant_js_code_for_test_scenario(agent_state, 'js/step-definitions/js-combined-no-comments.js')
    # json.dump(agent_state['relevant_js_code'], open("relevant_js_code.json", "w"), indent=2)
    json.dump(agent_state, open("agent_state.json", "w"), indent=2)
    agent_state = execute_tests(agent_state)
    

    # print("Final Agent State:")
    # print(agent_state)

if __name__ == "__main__":
    main()

