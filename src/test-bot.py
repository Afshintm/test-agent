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
from tempfile import TemporaryDirectory
import subprocess
import glob

import numpy as np  # Numpy for numerical operations
from langchain_core.tools import tool
from langchain.agents import create_tool_calling_agent, AgentExecutor
from langchain_core.tools import tool, StructuredTool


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
        
        # print(f"Found {len(relevant_code.get('relevant_step_definitions', []))} relevant step definitions")
        # print(f"Found {len(relevant_code.get('relevant_page_methods', []))} relevant page methods")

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


    return code.strip().startswith("async ") or code.strip().startswith("open()")


# use LangChain decorator way to define a tool
class WDIOArgs(BaseModel):
    relevant_js_code: Dict
    url: str
    login_url: Optional[str] = None

@tool("webdriverio_runner_tool", args_schema=WDIOArgs)
def webdriverio_runner_tool(relevant_js_code: Dict, url: str, login_url: Optional[str] = None) -> str:
    """Runs WebdriverIO+Cucumber steps against the given URL and returns a structured JSON result."""
    return _webdriverio_runner_impl(relevant_js_code, url, login_url)
# use LangChain decorator way to define a tool

# Keep the heavy implementation in a plain function so you can call it directly if needed.
def _webdriverio_runner_impl(relevant_js_code: Dict, url: str, login_url: Optional[str] = None) -> str:
    """
    Execute WebdriverIO + Cucumber steps extracted in relevant_js_code against the given URL.
    Prerequisites (run once in your repo):
      npm i -D webdriverio @wdio/cli @wdio/local-runner @wdio/cucumber-framework \
              chromedriver wdio-chromedriver-service @wdio/spec-reporter @wdio/json-reporter chai

    Args:
        relevant_js_code: Dict with step definitions, page methods, selectors, execution_order
        url: Target URL for testing (TEST_URL)
        login_url: Login page URL if needed (LOGIN_URL)
    Returns:
        JSON string with structured test result
    """
    try:
        print("Running WebdriverIO tests...")

        import shutil
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "."))
        
        tmpdir = os.path.abspath(os.path.join(project_root, "wdio_work"))

        print("Using temporary directory:", tmpdir)

        # Optional: start clean each run
        if os.path.exists(tmpdir):
            shutil.rmtree(tmpdir)
        os.makedirs(os.path.join(tmpdir, "features"), exist_ok=True)
        os.makedirs(os.path.join(tmpdir, "step-definitions"), exist_ok=True)

        # 1) Create minimal WDIO config (CJS)
        wdio_conf = r'''
            exports.config = {
            runner: 'local',
            specs: ['./wdio_work/features/**/*.feature'],
            maxInstances: 1,
            capabilities: [{
                browserName: 'chrome',
                'goog:chromeOptions': {
                args: ['--headless=new', '--no-sandbox', '--disable-dev-shm-usage', '--window-size=1920,1080']
                }
            }],
            logLevel: 'info',
            framework: 'cucumber',
            cucumberOpts: {
                require: ['./wdio_work/step-definitions/steps.js'],
                timeout: 120000
            },
            services: ['chromedriver'],
            reporters: ['spec', ['json', {
                outputDir: './wdio_work/',
                outputFileFormat: function(opts) {
                return `wdio-results-${opts.cid}.json`;
                }
            }]]
            };
            '''

        with open(os.path.join(tmpdir, "wdio.conf.js"), "w", encoding="utf-8") as f:
            f.write(wdio_conf)

        # 2) Build the Feature file from execution_order
        exec_order = relevant_js_code.get("execution_order", []) or [
            "Given I am on the shop page",
            "When I click on merchant tile button",
            "When I click on Shop now",
            "Then I verify cashrewards login page is displayed"
        ]

        feature_lines = [
            "@RegressionTests @ShopOffersFeature",
            "Feature: Shop",
            "  Test Automation for Shop",
            "",
            "  @ShopOffersLoggedout @LoggedoutUsers",
            "  Scenario: Logged out user clicks on merchant tile and click shop now, redirected to log in page",
        ]

        for step in exec_order:
            feature_lines.append(f"    {step}")

        with open(os.path.join(tmpdir, "features", "test.feature"), "w", encoding="utf-8") as f:
            f.write("\n".join(feature_lines) + "\n")

        # 3) Build a minimal ShopPage + SharedVariables stubs from relevant_js_code
        selectors = {s.get("selector_name"): s.get("selector_value")
                     for s in relevant_js_code.get("relevant_selectors", [])}

        featured_sel = selectors.get("featuredOffers", "h4=Offers you won't want to miss")
        shop_now_sel = selectors.get("btnShopNow", "#btn-shop-now")

        shop_page_js = '''
        // filepath: shop.page.js (generated)
        class ShopPage {
        get featuredOffers() { return $("%AFEATURED%"); }
        get btnShopNow() { return $('%SHOPNOW%'); }
        get mobileOnlyStoreText() { 
            // Optional element: if not present, isExisting() will be false
            return $('#mobile-only-store-text');
        }

        async open() {
            const target = process.env.TEST_URL || '/';
            await browser.url(target);
            await browser.maximizeWindow();
        }

        async clickOnFeaturedOffers() {
            const el = this.featuredOffers;
            await el.scrollIntoView({ block: 'center', inline: 'nearest' });
            await el.click();
        }

        async clickOnShopNow() {
            const el = this.btnShopNow;
            await el.scrollIntoView({ block: 'center', inline: 'nearest' });
            await el.click();
        }
        }

        module.exports = new ShopPage();
        '''.replace("%AFEATURED%", featured_sel).replace("%SHOPNOW%", shop_now_sel)

        with open(os.path.join(tmpdir, "step-definitions", "shop.page.js"), "w", encoding="utf-8") as f:
            f.write(shop_page_js)

        shared_js = '''
        // filepath: shared-variables.js (generated)
        class VariableKeys {
        static MERCHANT = "merchant";
        static DEVICE = "device";
        static BULKERRORS = "bulk_errors";
        static COOKIES = "cookies";
        }
        class SharedVariables {
        static _vars = new Map();
        static set(key, val) { this._vars.set(key, val); }
        static get(key) { return this._vars.get(key); }
        }
        module.exports = { VariableKeys, SharedVariables };
        '''
        with open(os.path.join(tmpdir, "step-definitions", "shared-variables.js"), "w", encoding="utf-8") as f:
            f.write(shared_js)
        
        # 4) Build step definitions file
        #    - Always add a robust Given for "I am on the shop page"
        #    - Append relevant When/Then blocks from relevant_js_code
        steps_header = '''
        // filepath: steps.js (generated)
        const { Given, When, Then } = require('@wdio/cucumber-framework');
        const chai = require('chai');
        const ShopPage = require('./shop.page');
        const { VariableKeys, SharedVariables } = require('./shared-variables');

        // Robust Given matching your scenario text exactly:
        Given(/^I am on the shop page$/, async () => {
        await ShopPage.open();
        });
        '''
        # Filter and include only executable step blocks (skip class methods)
        def pick_steps(items: List[Dict], types: Optional[List[str]] = None) -> List[str]:
            out = []
            for x in items or []:
                if types and x.get("step_type") not in types:
                    continue
                code = (x.get("code") or "").strip()
                if not code:
                    continue
                # Ensure they start with Given/When/Then( ... ) not "async foo()"
                if code.startswith("Given(") or code.startswith("When(") or code.startswith("Then("):
                    out.append(code if code.endswith(");") else (code + ";"))
            return out

        step_blocks = []
        step_blocks.extend(pick_steps(relevant_js_code.get("relevant_step_definitions", []), types=["When", "Then"]))

        steps_js = steps_header + "\n\n" + "\n\n".join(step_blocks) + "\n"
        with open(os.path.join(tmpdir, "step-definitions", "steps.js"), "w", encoding="utf-8") as f:
            f.write(steps_js)

        # 5) Run WDIO
        env = os.environ.copy()
        env["TEST_URL"] = url or ""
        if login_url:
            env["LOGIN_URL"] = login_url

        # Use absolute paths and run from the project root (so node_modules is found)
        abs_conf = os.path.join(tmpdir, "wdio.conf.js")
        abs_spec = os.path.join(tmpdir, "features", "test.feature")

        cmd = ["npx", "wdio", "run", abs_conf, "--spec", abs_spec]

        # Help module resolution on Windows
        env["NODE_PATH"] = os.path.join(project_root, "node_modules")
        env["PATH"] = os.pathsep.join([
            os.path.join(project_root, "node_modules", ".bin"),
            env.get("PATH", "")
        ])

        # Optional diagnostics: ensure the executable is found
        # Define npx_cmd BEFORE using it and prepare a robust fallback
        import shutil
        npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
        wdio_cli = os.path.join(project_root, "node_modules", "@wdio", "cli", "bin", "wdio.js")
        npx_path = shutil.which(npx_cmd, path=os.pathsep.join([
            os.path.join(project_root, "node_modules", ".bin"),
            os.environ.get("PATH", "")
        ]))

        # Build the command (prefer npx if available, else use node + wdio.js)
        if npx_path:
            cmd = [npx_cmd, "wdio", "run", abs_conf, "--spec", abs_spec]
        else:
            cmd = ["node", wdio_cli, "run", abs_conf, "--spec", abs_spec]

        print("Using project root:", project_root)
        print("wdio.conf exists:", os.path.exists(abs_conf))
        print("feature exists:", os.path.exists(abs_spec))
        print("which npx:", npx_path)
        print("Running command:", " ".join(cmd))

        result = subprocess.run(
            cmd,
            cwd=project_root,              
            env=env,
            capture_output=True,
            text=True,
            timeout=20000
        )

        # 6) Parse results
        json_results = []
        for fp in glob.glob(os.path.join(tmpdir, "wdio-results-*.json")):
            try:
                with open(fp, "r", encoding="utf-8") as jf:
                    data = json.load(jf)
                    json_results.append(data)
            except Exception:
                pass

        def summarize_from_json(json_runs: List[Dict]) -> Dict:
            scenarios = 0
            passed = 0
            failed = 0
            details = []
            for run in json_runs:
                # Reporter format differs by version; try standard fields:
                suites = run.get("suites") or []
                for suite in suites:
                    for test in suite.get("tests", []):
                        scenarios += 1
                        state = test.get("state") or test.get("pass") and "passed" or "failed"
                        if state == "passed":
                            passed += 1
                        else:
                            failed += 1
                        details.append({
                            "title": test.get("title"),
                            "state": state,
                            "duration": test.get("duration"),
                            "error": test.get("error")
                        })
            status = "PASSED" if failed == 0 else "FAILED"
            return {
                "engine": "WebdriverIO+Cucumber",
                "status": status,
                "total": scenarios,
                "passed": passed,
                "failed": failed,
                "details": details
            }

        if json_results:
            summary = summarize_from_json(json_results)
        else:
            # Fallback: use return code + stdout
            status = "PASSED" if result.returncode == 0 else "FAILED"
            summary = {
                "engine": "WebdriverIO+Cucumber",
                "status": status,
                "total": None,
                "passed": None,
                "failed": None,
                "details": [],
                "stdout_tail": result.stdout[-2000:],
                "stderr_tail": result.stderr[-2000:]
            }

        summary["return_code"] = result.returncode
        return json.dumps(summary)

    except Exception as e:
        return json.dumps({
            "engine": "WebdriverIO+Cucumber",
            "status": "ERROR",
            "error": str(e)
        })

def execute_tests(state: Dict) -> Dict:
    """
    LangGraph node: Execute the relevant WebdriverIO+Cucumber JS steps against the URL.
    Uses webdriverio_runner_tool to run the test and returns structured results.
    """
    try:
        url = state.get('url', '')
        login_url = state.get('login_url') or ''
        relevant_js_code = state.get('relevant_js_code', {})

        if not relevant_js_code:
            state["test_execution_result"] = {
                "engine": "WebdriverIO+Cucumber",
                "status": "ERROR",
                "error": "No relevant_js_code found in state"
            }
            return state

        # Call StructuredTool via .invoke with a single dict (fixes both warning and error)
        raw = webdriverio_runner_tool.invoke({
            "relevant_js_code": relevant_js_code,
            "url": url,
            "login_url": login_url
        })

        try:
            state["test_execution_result"] = json.loads(raw)
        except Exception:
            state["test_execution_result"] = {
                "engine": "WebdriverIO+Cucumber",
                "status": "ERROR",
                "raw": raw
            }
        return state

    except Exception as e:
        logger.error(f"execute_tests failed: {e}")
        state["test_execution_result"] = {
            "engine": "WebdriverIO+Cucumber",
            "status": "ERROR",
            "error": str(e)
        }
        return state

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
    workflow.add_node("find_relevant_js_code", find_relevant_js_code_for_test_scenario)  # Step 2: Find relevant JS code
    workflow.add_node("execute_tests", execute_tests)         # Step 3: Execute Js code for the BDD test based on analysis and available JS Code
    workflow.add_node("craft_response", craft_response)     # Step 4: Generate a response based on retrieved data. Complete with the function to craft a response

    # Main flow edges
    workflow.add_edge(START, "analyze_website")
    workflow.add_edge("analyze_website", "find_relevant_js_code")  # Find relevant JS code.
    workflow.add_edge("find_relevant_js_code", "execute_tests")  # Execute tests based on analysis.
    workflow.add_edge("execute_tests", "craft_response")  # craft the response.
    workflow.add_edge("craft_response", END)

    return workflow


def _webdriverio_runner_impl_new(relevant_js_code: Dict, url: str, login_url: Optional[str] = None) -> str:
    """
    Execute WebdriverIO + Cucumber steps extracted in relevant_js_code against the given URL.
    Prerequisites (run once in your repo):
      npm i -D webdriverio @wdio/cli @wdio/local-runner @wdio/cucumber-framework \
              chromedriver wdio-chromedriver-service @wdio/spec-reporter @wdio/json-reporter chai

    Args:
        relevant_js_code: Dict with step definitions, page methods, selectors, execution_order
        url: Target URL for testing (TEST_URL)
        login_url: Login page URL if needed (LOGIN_URL)
    Returns:
        JSON string with structured test result
    """
    try:
        print("Running WebdriverIO tests...")

        import shutil
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "."))
        
        tmpdir = os.path.abspath(os.path.join(project_root, "jscode"))

        print("Using temporary directory:", tmpdir)

        # # Optional: start clean each run
        # if os.path.exists(tmpdir):
        #     shutil.rmtree(tmpdir)
        # os.makedirs(os.path.join(tmpdir, "features"), exist_ok=True)
        # os.makedirs(os.path.join(tmpdir, "step-definitions"), exist_ok=True)
        # os.makedirs(os.path.join(tmpdir, "pageobjects"), exist_ok=True)
        # os.makedirs(os.path.join(tmpdir, "tools"), exist_ok=True)

        # # 1) Create minimal WDIO config (CJS)
        # wdio_conf = r'''
        #     exports.config = {
        #     runner: 'local',
        #     specs: ['./jscode/features/**/*.feature'],
        #     maxInstances: 1,
        #     capabilities: [{
        #         browserName: 'chrome',
        #         'goog:chromeOptions': {
        #         args: ['--headless=new', '--no-sandbox', '--disable-dev-shm-usage', '--window-size=1920,1080']
        #         }
        #     }],
        #     logLevel: 'info',
        #     framework: 'cucumber',
        #     cucumberOpts: {
        #         require: ['./jscode/step-definitions/steps.js'],
        #         timeout: 120000
        #     },
        #     services: ['chromedriver'],
        #     reporters: ['spec', ['json', {
        #         outputDir: './jscode/',
        #         outputFileFormat: function(opts) {
        #         return `wdio-results-${opts.cid}.json`;
        #         }
        #     }]]
        #     };
        #     '''

        # with open(os.path.join(tmpdir, "wdio.conf.js"), "w", encoding="utf-8") as f:
        #     f.write(wdio_conf)



        # 2) We assume jscode includes the necessary files
        

        # 5) Run WDIO
        env = os.environ.copy()
        env["TEST_URL"] = 'https://www.cashrewards.com.au/shop'
        if login_url:
            env["LOGIN_URL"] = 'https://www.cashrewards.com.au/account/login'

        # Use absolute paths and run from the project root (so node_modules is found)
        abs_conf = os.path.join(tmpdir, "wdio.conf.js")
        abs_spec = os.path.join(tmpdir, "features", "test.feature")

        cmd = ["npx", "wdio", "run", abs_conf, "--spec", abs_spec]

        # Help module resolution on Windows
        env["NODE_PATH"] = os.path.join(project_root, "node_modules")
        env["PATH"] = os.pathsep.join([
            os.path.join(project_root, "node_modules", ".bin"),
            env.get("PATH", "")
        ])

        # Optional diagnostics: ensure the executable is found
        # Define npx_cmd BEFORE using it and prepare a robust fallback
        import shutil
        npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
        wdio_cli = os.path.join(project_root, "node_modules", "@wdio", "cli", "bin", "wdio.js")
        npx_path = shutil.which(npx_cmd, path=os.pathsep.join([
            os.path.join(project_root, "node_modules", ".bin"),
            os.environ.get("PATH", "")
        ]))

        # Build the command (prefer npx if available, else use node + wdio.js)
        if npx_path:
            cmd = [npx_cmd, "wdio", "run", abs_conf, "--spec", abs_spec]
        else:
            cmd = ["node", wdio_cli, "run", abs_conf, "--spec", abs_spec]

        print("Using project root:", project_root)
        print("wdio.conf exists:", os.path.exists(abs_conf))
        print("feature exists:", os.path.exists(abs_spec))
        print("which npx:", npx_path)
        print("Running command:", " ".join(cmd))

        result = subprocess.run(
            cmd,
            cwd=project_root,              
            env=env,
            capture_output=True,
            text=True,
            timeout=20000
        )

        # 6) Parse results
        json_results = []
        for fp in glob.glob(os.path.join(tmpdir, "wdio-results-*.json")):
            try:
                with open(fp, "r", encoding="utf-8") as jf:
                    data = json.load(jf)
                    json_results.append(data)
            except Exception:
                pass

        def summarize_from_json(json_runs: List[Dict]) -> Dict:
            scenarios = 0
            passed = 0
            failed = 0
            details = []
            for run in json_runs:
                # Reporter format differs by version; try standard fields:
                suites = run.get("suites") or []
                for suite in suites:
                    for test in suite.get("tests", []):
                        scenarios += 1
                        state = test.get("state") or test.get("pass") and "passed" or "failed"
                        if state == "passed":
                            passed += 1
                        else:
                            failed += 1
                        details.append({
                            "title": test.get("title"),
                            "state": state,
                            "duration": test.get("duration"),
                            "error": test.get("error")
                        })
            status = "PASSED" if failed == 0 else "FAILED"
            return {
                "engine": "WebdriverIO+Cucumber",
                "status": status,
                "total": scenarios,
                "passed": passed,
                "failed": failed,
                "details": details
            }

        if json_results:
            summary = summarize_from_json(json_results)
        else:
            # Fallback: use return code + stdout
            status = "PASSED" if result.returncode == 0 else "FAILED"
            summary = {
                "engine": "WebdriverIO+Cucumber",
                "status": status,
                "total": None,
                "passed": None,
                "failed": None,
                "details": [],
                "stdout_tail": result.stdout[-2000:],
                "stderr_tail": result.stderr[-2000:]
            }

        summary["return_code"] = result.returncode
        return json.dumps(summary)

    except Exception as e:
        return json.dumps({
            "engine": "WebdriverIO+Cucumber",
            "status": "ERROR",
            "error": str(e)
        })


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
        tools = [agentic_tester]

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
        url="https://www.cashrewards.com.au/shop",
        login_url="https://www.cashrewards.com.au/account/login",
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

        @ShopOffersLoggedout @LoggedoutUsers
        Scenario: Logged out user clicks on merchant tile and click shop now, redirected to log in page
            Given I am on the shop page
            When I click on merchant tile button
            When I click on Shop now
            Then I verify cashrewards login page is displayed
    """

    # agent_state = analyze_website(agent_state)
    # agent_state = find_relevant_js_code_for_test_scenario(agent_state, 'js/step-definitions/js-combined-no-comments.js')
    # json.dump(agent_state['relevant_js_code'], open("relevant_js_code.json", "w"), indent=2)
    # agent_state = execute_tests(agent_state)
    # agent_state = craft_response(agent_state)

    agent_state = read_json_file_as_json_object("agent_state.json")

    temp_relevant_js_code = agent_state['relevant_js_code']
    # print("Relevant JS Code:", json.dumps(temp_relevant_js_code, indent=2))

    raw = _webdriverio_runner_impl_new(temp_relevant_js_code, agent_state['url'], agent_state['login_url'])
    agent_state["test_execution_result"] = json.loads(raw)
    
    json.dump(agent_state, open("agent_state_result.json", "w"), indent=2)

if __name__ == "__main__":
    main()

