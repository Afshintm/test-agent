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
import openai  # or your preferred AI API


import os
from dotenv import load_dotenv

load_dotenv()  # Load environment variables from .env file
OPEN_AI_API_KEY = os.getenv("OPEN_AI_API_KEY")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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
    
    async def run_test_suite(self, url: str, tests: List[Dict]) -> List[TestResult]:
        """Execute all generated tests"""
        results = []
        
        for test in tests:
            try:
                result = await self.execute_single_test(url, test)
                results.append(result)
            except Exception as e:
                logger.error(f"Test execution failed for {test.get('test_name')}: {e}")
                results.append(TestResult(
                    test_name=test.get('test_name', 'Unknown'),
                    url=url,
                    status='error',
                    execution_time=0,
                    details={'error': str(e)}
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
    
    def __init__(self, ai_client):
        self.ai_client = ai_client
    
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
        
        # Analyze the issue with AI to get suggestions
        prompt = f"""
        Test failed: {result.test_name}
        URL: {result.url}
        Issues found: {result.details['issues']}
        Test details: {json.dumps(result.details, indent=2)}
        
        Provide:
        1. Issue severity (low/medium/high/critical)
        2. Root cause analysis
        3. Specific fix recommendations with code examples if applicable
        4. Prevention strategies
        
        Format as JSON with fields: severity, description, suggested_fix
        """
        
        try:
            ai_response = await self.get_ai_response(prompt)
            suggestion = json.loads(ai_response)
            
            return Issue(
                type=result.test_name.split()[0].lower(),  # Extract test type
                severity=suggestion.get('severity', 'medium'),
                description='; '.join(result.details['issues']),
                suggested_fix=suggestion.get('suggested_fix')
            )
        except Exception as e:
            logger.error(f"AI analysis failed: {e}")
            return Issue(
                type='unknown',
                severity='medium',
                description='; '.join(result.details['issues']),
                suggested_fix="Manual investigation required"
            )
    
    async def get_ai_response(self, prompt: str) -> str:
        """Get AI response for issue analysis"""
        # Same implementation as in WebTestGenerator
        try:
            response = await self.ai_client.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1500
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"AI API call failed: {e}")
            return '{"severity": "medium", "description": "Analysis failed", "suggested_fix": "Manual review needed"}'

class AIWebTestingAgent:
    """Main agent orchestrating the testing process"""
    
    def __init__(self, ai_api_key: str):
        # Initialize AI client (example with OpenAI)
        self.ai_client = openai.AsyncClient(api_key=ai_api_key)
        
        self.test_generator = WebTestGenerator(self.ai_client)
        self.test_executor = WebTestExecutor()
        self.issue_analyzer = IssueAnalyzer(self.ai_client)
    
    async def test_website(self, url: str) -> Dict:
        """Complete testing workflow"""
        logger.info(f"Starting comprehensive test of {url}")
        
        try:
            # Step 1: Analyze website and generate tests
            logger.info("Analyzing website...")
            analysis = await self.test_generator.analyze_website(url)
            
            if 'error' in analysis:
                return {'error': analysis['error']}
            
            tests = analysis.get('suggested_tests', {}).get('tests', [])
            if not tests:
                return {'error': 'No tests could be generated'}
            
            logger.info(f"Generated {len(tests)} tests")
            
            # Step 2: Execute tests
            logger.info("Executing tests...")
            results = await self.test_executor.run_test_suite(url, tests)
            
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

# Example usage
async def main():

    # Initialize the agent with your AI API key
    # print(f'open_ai_api_key: {OPEN_AI_API_KEY}')
    agent = AIWebTestingAgent(ai_api_key=OPEN_AI_API_KEY)

    # Test a website
    # result = await agent.test_website("https://www.uat.aws.cashrewards.com.au/account/login")
    result = await agent.test_website("https://www.cashrewards.com.au/account/login")
    
    # Print results
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    asyncio.run(main())