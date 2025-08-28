import subprocess
import json
import os

def execute_tests(state: Dict) -> Dict:
    """
    Execute WebdriverIO/Cucumber tests directly using the WebdriverIO test runner
    """
    try:
        # Extract test scenario details
        query = state.get('query', '')
        url = state.get('url', '')
        login_url = state.get('login_url', '')
        
        # Create a temporary feature file for this specific scenario
        feature_content = f"""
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
        
        # Write temporary feature file
        temp_feature_path = "temp_test.feature"
        with open(temp_feature_path, 'w') as f:
            f.write(feature_content)
        
        # Set environment variables for the test
        env = os.environ.copy()
        env.update({
            'TEST_URL': url,
            'LOGIN_URL': login_url,
            'TEST_USERNAME': config.get('test_username', ''),
            'TEST_PASSWORD': config.get('test_password', '')
        })
        
        # Run WebdriverIO test
        cmd = [
            'npx', 'wdio', 'run', 'wdio.conf.js',
            '--spec', temp_feature_path,
            '--reporter', 'json'
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=env,
            timeout=300  # 5 minute timeout
        )
        
        # Parse test results
        if result.returncode == 0:
            # Parse JSON output from WebdriverIO
            try:
                test_results = json.loads(result.stdout)
                execution_result = {
                    "status": "PASSED",
                    "total_tests": 1,
                    "passed": 1,
                    "failed": 0,
                    "execution_time": test_results.get('duration', 0),
                    "details": test_results,
                    "stdout": result.stdout,
                    "stderr": result.stderr
                }
            except json.JSONDecodeError:
                execution_result = {
                    "status": "PASSED",
                    "message": "Test passed but couldn't parse detailed results",
                    "stdout": result.stdout,
                    "stderr": result.stderr
                }
        else:
            execution_result = {
                "status": "FAILED",
                "total_tests": 1,
                "passed": 0,
                "failed": 1,
                "error": result.stderr,
                "stdout": result.stdout,
                "return_code": result.returncode
            }
        
        # Cleanup
        if os.path.exists(temp_feature_path):
            os.remove(temp_feature_path)
        
        state["test_execution_result"] = execution_result
        return state
        
    except Exception as e:
        error_result = {
            "status": "ERROR",
            "error": str(e),
            "message": "Failed to execute WebdriverIO test"
        }
        state["test_execution_result"] = error_result
        return state

def execute_tests_with_playwright(state: Dict) -> Dict:
    """
    Execute tests using Playwright Test Runner which supports Cucumber
    """
    try:
        # Install playwright-cucumber if not already installed
        # npm install @playwright/test @cucumber/cucumber
        
        cmd = [
            'npx', 'playwright', 'test',
            '--config', 'playwright.config.js',
            '--grep', '@ShopOffersLoggedin'
        ]
        
        env = os.environ.copy()
        env.update({
            'TEST_URL': state.get('url', ''),
            'LOGIN_URL': state.get('login_url', ''),
            'TEST_USERNAME': config.get('test_username', ''),
            'TEST_PASSWORD': config.get('test_password', '')
        })
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=env,
            timeout=300
        )
        
        # Parse Playwright test results
        execution_result = {
            "engine": "Playwright",
            "status": "PASSED" if result.returncode == 0 else "FAILED",
            "output": result.stdout,
            "errors": result.stderr,
            "return_code": result.returncode
        }
        
        state["test_execution_result"] = execution_result
        return state
        
    except Exception as e:
        state["test_execution_result"] = {"status": "ERROR", "error": str(e)}
        return state

def execute_tests_with_nodejs(state: Dict) -> Dict:
    """
    Execute JavaScript tests directly using Node.js
    """
    try:
        # Create a Node.js script that runs the WebdriverIO/Cucumber test
        nodejs_script = f"""
        const {{ remote }} = require('webdriverio');
        const {{ Given, When, Then }} = require('@cucumber/cucumber');
        
        (async () => {{
            const browser = await remote({{
                capabilities: {{
                    browserName: 'chrome',
                    'goog:chromeOptions': {{
                        args: ['--headless', '--no-sandbox', '--disable-dev-shm-usage']
                    }}
                }}
            }});
            
            try {{
                // Execute the actual test steps from js-combined.js
                {read_js_file_as_string('js-combined.js')}
                
                // Set environment variables
                process.env.TEST_URL = '{state.get('url', '')}';
                process.env.LOGIN_URL = '{state.get('login_url', '')}';
                process.env.TEST_USERNAME = '{config.get('test_username', '')}';
                process.env.TEST_PASSWORD = '{config.get('test_password', '')}';
                
                // Run the specific scenario
                await runShopOffersScenario(browser);
                
                console.log(JSON.stringify({{
                    status: 'PASSED',
                    message: 'Test completed successfully'
                }}));
                
            }} catch (error) {{
                console.log(JSON.stringify({{
                    status: 'FAILED',
                    error: error.message,
                    stack: error.stack
                }}));
            }} finally {{
                await browser.deleteSession();
            }}
        }})();
        """
        
        # Write temporary Node.js script
        temp_script_path = "temp_test.js"
        with open(temp_script_path, 'w') as f:
            f.write(nodejs_script)
        
        # Execute Node.js script
        result = subprocess.run(
            ['node', temp_script_path],
            capture_output=True,
            text=True,
            timeout=300
        )
        
        # Parse results
        try:
            test_result = json.loads(result.stdout)
        except json.JSONDecodeError:
            test_result = {
                "status": "ERROR",
                "message": "Could not parse test output",
                "stdout": result.stdout,
                "stderr": result.stderr
            }
        
        # Cleanup
        if os.path.exists(temp_script_path):
            os.remove(temp_script_path)
        
        state["test_execution_result"] = test_result
        return state
        
    except Exception as e:
        state["test_execution_result"] = {"status": "ERROR", "error": str(e)}
        return state

def execute_tests_with_codeceptjs(state: Dict) -> Dict:
    """
    Execute tests using CodeceptJS which has better Cucumber integration
    """
    try:
        # CodeceptJS with WebdriverIO helper
        cmd = [
            'npx', 'codeceptjs', 'run',
            '--features',
            '--grep', '@ShopOffersLoggedin'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        execution_result = {
            "engine": "CodeceptJS",
            "status": "PASSED" if result.returncode == 0 else "FAILED",
            "output": result.stdout,
            "errors": result.stderr
        }
        
        state["test_execution_result"] = execution_result
        return state
        
    except Exception as e:
        state["test_execution_result"] = {"status": "ERROR", "error": str(e)}
        return state


def execute_tests_updated(state: Dict) -> Dict:
    """
    Execute tests using the best available engine for WebdriverIO/Cucumber
    """
    # Try engines in order of preference
    engines = [
        ("WebdriverIO", execute_tests_with_webdriverio),
        ("Playwright", execute_tests_with_playwright), 
        ("Node.js", execute_tests_with_nodejs),
        ("CodeceptJS", execute_tests_with_codeceptjs)
    ]
    
    for engine_name, engine_func in engines:
        try:
            print(f"Attempting to run tests with {engine_name}...")
            result = engine_func(state)
            
            if result["test_execution_result"]["status"] != "ERROR":
                print(f"Successfully executed tests with {engine_name}")
                return result
            else:
                print(f"{engine_name} failed, trying next engine...")
                continue
                
        except Exception as e:
            print(f"{engine_name} execution failed: {e}")
            continue
    
    # If all engines fail, return error
    state["test_execution_result"] = {
        "status": "FAILED",
        "error": "All test execution engines failed",
        "engines_tried": [engine[0] for engine in engines]
    }
    
    return state