## What is this repository for
This is an AI agent which is able to check website and
- Generate some tests 
- Execute the tests
- Provide test execution report and recommendations

### Key Components:
1. WebTestGenerator

Analyzes websites using both traditional methods and AI
Generates test scenarios automatically based on website structure
Creates tests for functionality, performance, accessibility, and security

2. WebTestExecutor

Executes tests using Selenium WebDriver
Supports different test types (performance, functionality, accessibility, security)
Captures detailed metrics and screenshots
Handles test failures gracefully

3. IssueAnalyzer

Analyzes failed tests using AI
Categorizes issues by severity
Generates specific fix recommendations
Provides root cause analysis

4. AIWebTestingAgent

Orchestrates the entire workflow
Generates comprehensive reports
Provides prioritized recommendations

Features:
Test Types Generated:

Performance tests (load times, resource analysis)
Functionality tests (forms, navigation, links)
Accessibility tests (alt text, form labels, ARIA)
Security tests (headers, HTTPS, basic vulnerabilities)

AI-Powered Capabilities:

Intelligent test generation based on website analysis
Automated issue diagnosis and solution suggestions
Context-aware recommendations
Severity assessment

Reporting:

Detailed test results with metrics
Issue categorization and prioritization
Actionable fix recommendations
Overall website health score

### Usage Example:

pythonagent = AIWebTestingAgent("your_llm_api_endpoint", "your_llm_api_key","your_llm_deployed_version", "your_llm_name")
result = await agent.test_website("https://www.cashrewards.com.au/account/login")
The agent will automatically generate tests, run them, analyze failures, and provide AI-generated solutions.

<<<<<<< HEAD
Usage Example:
pythonagent = AIWebTestingAgent(ai_api_key="your-key")
result = await agent.test_website("https://yoursite.com")
The agent will automatically generate tests, run them, analyze failures, and provide AI-generated solutions.
=======
### How to run locally
- Create a python environment
```
conda create -n your_env_name python=3.12
```

```
conda activate your_env_name
```

- Install the requirements.txt 
```
pip install -r requirements.txt
```

- Run the Agent within t_agent.py
```
python t_agent.py
```
>>>>>>> 2c11381f98257f89680db4b7f6c583a29beafa1c
