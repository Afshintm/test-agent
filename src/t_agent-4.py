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
from langgraph.graph import StateGraph, END  # State graph for managing states in LangChain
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
    analysis_result: str  # The result of the analysis
    test_execution_result: str  # The result of the test execution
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
        Provide the analysis result in a json format explaining the UI components and their behavior.
        """

        analysis_prompt = ChatPromptTemplate.from_messages([
            ("system", system_message),
            ("user", user_message)
        ])

        """Get AI response for test generation and analysis"""
        chain = analysis_prompt | llm | StrOutputParser()
        analysis_result = chain.invoke({"url": url, "status_code": response.status_code, "content_preview": response.text[:2000]})
        print("analysis:\n", analysis)
        state["analysis"] = analysis

        print("analysis_result:\n", analysis_result)
        state["analysis_result"] = analysis_result

        return state
            
    except Exception as e:
        logger.error(f"analyze_website failed: {e}")
        return state

def execute_tests(state: Dict) -> Dict:
    """
    Executes the tests based on the analysis results.

    Args:
        state (Dict): The current state of the workflow, containing the analysis results.

    Returns:
        Dict: The updated state with the test execution results.
    """
    try:
        # Simulate test execution
        test_execution_result = f"Executed tests for {state['url']} with analysis: {state['analysis_result']}"
        print("test_execution_result:\n", test_execution_result)
        state["test_execution_result"] = test_execution_result
        return state
    except Exception as e:
        logger.error(f"execute_tests failed: {e}")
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

        # Define tools available to the chatbot, such as web search
        tools = [agentic_tester]

        # Define the system prompt to set the behavior of the chatbot
        system_prompt = """You are a professional Web QA and Testing Engineer Agent, specializing in analysing a website and executing Behavior-Driven Development tests on the website.
                           Your goal is to:
                           1- Analyse the website, 
                           2- execute the BDD test based on the analysis and provide steps
                           3- provide the test result.
                           4- If the test is failing, provide accurate reasons for failing tests and provide the solution to fix the tests based on the analysis and provided context.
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
        analysis={},
        analysis_result="",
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
        Given I am on the login page
        When I log in with a newly created user account
        Then I should be on the shop page
        When I click on merchant tile button
        When I click on Shop now
        Then I validate the merchant page redirect occurred
    """

    agent_state = analyze_website(agent_state)

    print("Final Agent State:")
    print(agent_state)

if __name__ == "__main__":
    main()

# class JavaScriptExtractor:
#     def __init__(self):
        
#     def get_javascript_code_snippets(self) -> str:
#         """
#         Retrieve JavaScript code snippets for testing.

#         Returns:
#             str: JavaScript code snippets.
#         """
#         return """
#         combineed js files in a single js file and remove comments and whitespace and return the final js file as str
#         """
#         js_code = read_js_files()

#     def extract_js_code(self, url: str, login_url: str) -> str:

#         javascript_code_snippets = self.get_javascript_code_snippets()

#         context = f"""
#         In the context of testing website: {url}
#         with the login URL: {login_url} the following JavaScript code snippets developed using  WebDriverIO and cucumber-framework that our test are developed:

#         ```
#         {javascript_code_snippets}
#         ```
#         Execute the following BDD Tests on the website.
#         The expected outcome is that the tests should pass successfully.
#         If any test fails, the agent should provide accurate reasons for the failure and suggest a solution to fix the issue.        

#         The BDD test scenarios are as follows:        
#         {bdd_test_scenarios}
        
#         """
