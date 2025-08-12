import asyncio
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
from langchain.prompts import PromptTemplate
from pydantic import BaseModel, Field
from dotenv import load_dotenv
import os


load_dotenv()  # Load environment variables from .env file
#OPEN_AI_API_KEY = os.getenv("OPEN_AI_API_KEY")

config = {
    "azure_api_key": os.getenv("AZURE_OPENAI_KEY"),
    "azure_endpoint": os.getenv("AZURE_OPENAI_ENDPOINT"),
    "azure_model_name": os.getenv("CHATGPT_MODEL"),
    "azure_api_version": os.getenv("AZURE_OPENAI_APIVERSION")
}



# Example usage
async def main():
    # Initialize the agent with your Azure OpenAI configuration
    print(f'azure_endpoint: {config["azure_endpoint"]}')
    print(f'azure_api_key: {config["azure_api_key"]}')
    print(f'azure_model_name: {config["azure_model_name"]}')
    print(f'azure_api_version: {config["azure_api_version"]}')

    agent = AIWebTestingAgent(
        azure_endpoint=config["azure_endpoint"],
        api_key=config["azure_api_key"],
        api_version=config["azure_api_version"],
        deployment_name=config["azure_model_name"]
    )
    
    # Test a website
    result = await agent.test_website("https://example.com")
    
    # Print results
    print(json.dumps(result, indent=2, default=str))

# Alternative initialization for environment variables
async def main_with_env():
    import os
    
    agent = AIWebTestingAgent(
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview"),
        deployment_name=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4o")
        )
    
    # Test a website
    result = await agent.test_website("https://example.com")
    
    # Print results
    print(json.dumps(result, indent=2, default=str))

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
            temperature=0.1,
            max_tokens=2000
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
    
    async def generate_tests(self, url: str, analysis: Dict) -> TestSuite:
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
            
            response = await self.llm.ainvoke(messages)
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
    
    async def analyze_issue(self, test_result: 'TestResult') -> IssueAnalysis:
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
            
            response = await self.llm.ainvoke(messages)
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
    
    async def analyze_website(self, url: str) -> Dict:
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
            
            Return as JSON with test_name, test_type, priority, and steps.
            """
            
            ai_response = await self.get_ai_response(prompt)
            analysis['suggested_tests'] = json.loads(ai_response)
            
            return analysis
            
        except Exception as e:
            logger.error(f"Website analysis failed: {e}")
            return {'error': str(e)}
    
    async def get_ai_response(self, prompt: str) -> str:
        """Get AI response for test generation and analysis"""
        # Placeholder for AI API call - replace with your preferred AI service
        # Example using OpenAI API:
        try:
            response = await self.ai_client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2000
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"AI API call failed: {e}")
            return '{"tests": []}'

class WebTestExecutor:
    """Executes generated tests against web applications"""
    
    def __init__(self):
        self.driver = None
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
    
    async def run_test_suite(self, url: str, test_suite: TestSuite) -> List[TestResult]:
        """Execute all generated tests"""
        results = []
        
        for test in test_suite.tests:
            try:
                result = await self.execute_single_test(url, test.dict())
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
    
    async def execute_single_test(self, url: str, test: Dict) -> TestResult:
        """Execute a single test case"""
        start_time = asyncio.get_event_loop().time()
        test_name = test.get('test_name', 'Unnamed Test')
        
        try:
            if test.get('test_type') == 'performance':
                return await self.run_performance_test(url, test)
            elif test.get('test_type') == 'functionality':
                return await self.run_functionality_test(url, test)
            elif test.get('test_type') == 'accessibility':
                return await self.run_accessibility_test(url, test)
            elif test.get('test_type') == 'security':
                return await self.run_security_test(url, test)
            else:
                return await self.run_generic_test(url, test)
                
        except Exception as e:
            execution_time = asyncio.get_event_loop().time() - start_time
            return TestResult(
                test_name=test_name,
                url=url,
                status='error',
                execution_time=execution_time,
                details={'error': str(e)}
            )
    
    async def run_performance_test(self, url: str, test: Dict) -> TestResult:
        """Run performance-related tests"""
        start_time = asyncio.get_event_loop().time()
        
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
        
        execution_time = asyncio.get_event_loop().time() - start_time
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
    
    async def run_functionality_test(self, url: str, test: Dict) -> TestResult:
        """Run functionality tests"""
        start_time = asyncio.get_event_loop().time()
        
        self.driver.get(url)
        issues = []
        
        # Test form functionality
        forms = self.driver.find_elements(By.TAG_NAME, 'form')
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
        
        execution_time = asyncio.get_event_loop().time() - start_time
        status = 'pass' if not issues else 'fail'
        
        return TestResult(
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
    
    async def run_accessibility_test(self, url: str, test: Dict) -> TestResult:
        """Run accessibility tests"""
        start_time = asyncio.get_event_loop().time()
        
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
        
        execution_time = asyncio.get_event_loop().time() - start_time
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
    
    async def run_security_test(self, url: str, test: Dict) -> TestResult:
        """Run basic security tests"""
        start_time = asyncio.get_event_loop().time()
        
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
        
        execution_time = asyncio.get_event_loop().time() - start_time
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
    
    async def run_generic_test(self, url: str, test: Dict) -> TestResult:
        """Run generic tests"""
        start_time = asyncio.get_event_loop().time()
        
        self.driver.get(url)
        
        # Basic checks
        title = self.driver.title
        current_url = self.driver.current_url
        
        issues = []
        if not title:
            issues.append("Page has no title")
        if current_url != url:
            issues.append(f"URL redirect detected: {url} -> {current_url}")
        
        execution_time = asyncio.get_event_loop().time() - start_time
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
    
    async def analyze_results(self, results: List[TestResult]) -> List[Issue]:
        """Analyze test results and identify issues"""
        issues = []
        
        for result in results:
            if result.status in ['fail', 'error']:
                issue = await self.create_issue_from_result(result)
                if issue:
                    issues.append(issue)
        
        return issues
    
    async def create_issue_from_result(self, result: TestResult) -> Optional[Issue]:
        """Create an issue object from a failed test result"""
        if not result.details.get('issues'):
            return None
        
        try:
            # Use LangChain for structured analysis
            analysis = await self.langchain_client.analyze_issue(result)
            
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
                 deployment_name: str = "gpt-4o"):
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
        
        self.test_generator = WebTestGenerator(self.langchain_client)
        self.test_executor = WebTestExecutor()
        self.issue_analyzer = IssueAnalyzer(self.langchain_client)
    
    async def test_website(self, url: str) -> Dict:
        """Complete testing workflow"""
        logger.info(f"Starting comprehensive test of {url}")
        
        try:
            # Step 1: Analyze website and generate tests
            logger.info("Analyzing website...")
            analysis = await self.test_generator.analyze_website(url)
            
            if 'error' in analysis:
                return {'error': analysis['error']}
            
            test_suite = analysis.get('suggested_tests')
            if not test_suite or not test_suite.get('tests'):
                return {'error': 'No tests could be generated'}
            
            # Convert to TestSuite object if needed
            if isinstance(test_suite, dict):
                test_suite = TestSuite(**test_suite)
            
            logger.info(f"Generated {len(test_suite.tests)} tests")
            
            # Step 2: Execute tests
            logger.info("Executing tests...")
            results = await self.test_executor.run_test_suite(url, test_suite)
            
            # Step 3: Analyze results and generate solutions
            logger.info("Analyzing results...")
            issues = await self.issue_analyzer.analyze_results(results)
            
            # Step 4: Generate comprehensive report
            report = self.generate_report(url, analysis, results, issues)
            
            logger.info(f"Testing completed. Found {len(issues)} issues")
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
    asyncio.run(main())