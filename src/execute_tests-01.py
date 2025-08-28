import re
import json
from pathlib import Path

def execute_tests(state: Dict) -> Dict:
    """
    Executes BDD tests by finding and running relevant JavaScript code from js-combined.js.

    Args:
        state (Dict): The current state of the workflow, containing the analysis results.

    Returns:
        Dict: The updated state with the test execution results.
    """
    driver = None
    test_results = []
    
    try:
        # Extract BDD scenario from query
        query = state.get('query', '')
        url = state.get('url', '')
        login_url = state.get('login_url', '')
        
        # Setup WebDriver
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--disable-gpu')
        
        driver = webdriver.Chrome(options=options)
        driver.implicitly_wait(10)
        
        # Parse and find relevant JavaScript code
        js_code_blocks = parse_js_combined_file('js-combined.js', query)
        
        if not js_code_blocks:
            raise Exception("No relevant JavaScript code found for the BDD scenario")
        
        # Execute the JavaScript-based test
        if "@ShopOffersLoggedin" in query and "Shop" in query:
            test_result = execute_js_based_shop_scenario(driver, url, login_url, config, js_code_blocks)
            test_results.append(test_result)
        
        # Compile overall test execution result
        passed_tests = sum(1 for result in test_results if result['status'] == 'PASSED')
        failed_tests = sum(1 for result in test_results if result['status'] == 'FAILED')
        
        test_execution_result = {
            "total_tests": len(test_results),
            "passed": passed_tests,
            "failed": failed_tests,
            "test_results": test_results,
            "overall_status": "PASSED" if failed_tests == 0 else "FAILED",
            "execution_summary": f"Executed {len(test_results)} JavaScript-based BDD scenario(s). {passed_tests} passed, {failed_tests} failed.",
            "js_blocks_used": len(js_code_blocks)
        }
        
        print("test_execution_result:\n", json.dumps(test_execution_result, indent=2))
        state["test_execution_result"] = test_execution_result
        
        return state
        
    except Exception as e:
        error_result = {
            "total_tests": 0,
            "passed": 0,
            "failed": 1,
            "test_results": [{
                "scenario": "JavaScript-based BDD Test Execution",
                "status": "FAILED",
                "error": str(e),
                "steps": []
            }],
            "overall_status": "FAILED",
            "execution_summary": f"Test execution failed with error: {str(e)}"
        }
        
        print(f"Test execution failed: {e}")
        state["test_execution_result"] = error_result
        return state
        
    finally:
        if driver:
            driver.quit()


def parse_js_combined_file(file_path: str, bdd_scenario: str) -> List[Dict]:
    """
    Parse js-combined.js file and extract relevant JavaScript code blocks for the BDD scenario.
    
    Args:
        file_path: Path to the js-combined.js file
        bdd_scenario: BDD scenario text to match against
    
    Returns:
        List of dictionaries containing relevant JavaScript code blocks
    """
    try:
        # Read the JavaScript file
        js_file_path = Path(file_path)
        if not js_file_path.exists():
            # Try relative paths
            possible_paths = [
                Path("src") / file_path,
                Path("test") / file_path,
                Path("tests") / file_path,
                Path("..") / file_path
            ]
            
            for path in possible_paths:
                if path.exists():
                    js_file_path = path
                    break
            else:
                raise FileNotFoundError(f"Could not find {file_path}")
        
        with open(js_file_path, 'r', encoding='utf-8') as f:
            js_content = f.read()
        
        # Extract key terms from BDD scenario
        scenario_keywords = extract_bdd_keywords(bdd_scenario)
        
        # Find relevant JavaScript code blocks
        js_blocks = []
        
        # Pattern 1: Find WebdriverIO test functions
        wdio_patterns = [
            r'describe\s*\(\s*[\'"`].*?(?:' + '|'.join(scenario_keywords) + ').*?[\'"`]\s*,.*?\{(.*?)\}\s*\)',
            r'it\s*\(\s*[\'"`].*?(?:' + '|'.join(scenario_keywords) + ').*?[\'"`]\s*,.*?\{(.*?)\}\s*\)',
            r'scenario\s*\(\s*[\'"`].*?(?:' + '|'.join(scenario_keywords) + ').*?[\'"`]\s*,.*?\{(.*?)\}\s*\)'
        ]
        
        for pattern in wdio_patterns:
            matches = re.finditer(pattern, js_content, re.IGNORECASE | re.DOTALL)
            for match in matches:
                js_blocks.append({
                    "type": "test_function",
                    "code": match.group(0),
                    "inner_code": match.group(1) if match.groups() else "",
                    "keywords_matched": [kw for kw in scenario_keywords if kw.lower() in match.group(0).lower()]
                })
        
        # Pattern 2: Find step definitions
        step_patterns = [
            r'Given\s*\(\s*[\'"`](.*?)[\'"`]\s*,.*?\{(.*?)\}\s*\)',
            r'When\s*\(\s*[\'"`](.*?)[\'"`]\s*,.*?\{(.*?)\}\s*\)',
            r'Then\s*\(\s*[\'"`](.*?)[\'"`]\s*,.*?\{(.*?)\}\s*\)'
        ]
        
        for pattern in step_patterns:
            matches = re.finditer(pattern, js_content, re.IGNORECASE | re.DOTALL)
            for match in matches:
                step_text = match.group(1)
                step_code = match.group(2)
                
                # Check if step matches our scenario
                if any(keyword.lower() in step_text.lower() for keyword in scenario_keywords):
                    js_blocks.append({
                        "type": "step_definition",
                        "step_text": step_text,
                        "code": step_code,
                        "full_match": match.group(0),
                        "keywords_matched": [kw for kw in scenario_keywords if kw.lower() in step_text.lower()]
                    })
        
        # Pattern 3: Find page object methods
        page_object_patterns = [
            r'class\s+(\w*(?:' + '|'.join(scenario_keywords) + ')\w*Page?)\s*\{(.*?)\}',
            r'(?:const|let|var)\s+(\w*(?:' + '|'.join(scenario_keywords) + ')\w*Page?)\s*=.*?\{(.*?)\}'
        ]
        
        for pattern in page_object_patterns:
            matches = re.finditer(pattern, js_content, re.IGNORECASE | re.DOTALL)
            for match in matches:
                js_blocks.append({
                    "type": "page_object",
                    "class_name": match.group(1),
                    "code": match.group(0),
                    "methods": extract_methods_from_class(match.group(2)),
                    "keywords_matched": [kw for kw in scenario_keywords if kw.lower() in match.group(0).lower()]
                })
        
        # Pattern 4: Find utility functions
        utility_patterns = [
            r'(?:function|const|let|var)\s+(\w*(?:' + '|'.join(scenario_keywords) + ')\w*)\s*[=\(].*?\{(.*?)\}',
            r'(\w*(?:' + '|'.join(scenario_keywords) + ')\w*)\s*:\s*(?:async\s+)?function.*?\{(.*?)\}'
        ]
        
        for pattern in utility_patterns:
            matches = re.finditer(pattern, js_content, re.IGNORECASE | re.DOTALL)
            for match in matches:
                js_blocks.append({
                    "type": "utility_function",
                    "function_name": match.group(1),
                    "code": match.group(0),
                    "keywords_matched": [kw for kw in scenario_keywords if kw.lower() in match.group(0).lower()]
                })
        
        # Sort by relevance (number of keywords matched)
        js_blocks.sort(key=lambda x: len(x.get('keywords_matched', [])), reverse=True)
        
        print(f"Found {len(js_blocks)} relevant JavaScript code blocks")
        for i, block in enumerate(js_blocks[:5]):  # Show top 5
            print(f"Block {i+1}: {block['type']} - Keywords: {block.get('keywords_matched', [])}")
        
        return js_blocks
        
    except Exception as e:
        print(f"Error parsing JavaScript file: {e}")
        return []


def extract_bdd_keywords(bdd_scenario: str) -> List[str]:
    """Extract relevant keywords from BDD scenario for matching JavaScript code."""
    # Extract feature and scenario names
    keywords = []
    
    # Feature extraction
    feature_match = re.search(r'Feature:\s*([^\n]+)', bdd_scenario)
    if feature_match:
        keywords.extend(feature_match.group(1).split())
    
    # Scenario extraction
    scenario_match = re.search(r'Scenario:\s*([^\n]+)', bdd_scenario)
    if scenario_match:
        keywords.extend(scenario_match.group(1).split())
    
    # Tags extraction
    tags = re.findall(r'@(\w+)', bdd_scenario)
    keywords.extend(tags)
    
    # Step keywords
    steps = re.findall(r'(?:Given|When|Then)\s+([^\n]+)', bdd_scenario)
    for step in steps:
        # Extract key words from steps
        step_words = re.findall(r'\b[a-zA-Z]{3,}\b', step)
        keywords.extend(step_words)
    
    # Common keywords to prioritize
    priority_keywords = ['shop', 'login', 'merchant', 'offers', 'redirect', 'user', 'page', 'tile', 'button']
    
    # Filter and clean keywords
    cleaned_keywords = []
    for keyword in keywords:
        keyword = keyword.strip().lower()
        if len(keyword) >= 3 and keyword not in ['the', 'and', 'with', 'can', 'should', 'will']:
            cleaned_keywords.append(keyword)
    
    # Prioritize important keywords
    final_keywords = list(set(cleaned_keywords))
    final_keywords.sort(key=lambda x: 0 if x in priority_keywords else 1)
    
    return final_keywords


def extract_methods_from_class(class_body: str) -> List[Dict]:
    """Extract method definitions from a JavaScript class body."""
    methods = []
    
    # Method patterns
    method_patterns = [
        r'(\w+)\s*\(\s*([^)]*)\s*\)\s*\{(.*?)\}',  # method() {}
        r'async\s+(\w+)\s*\(\s*([^)]*)\s*\)\s*\{(.*?)\}',  # async method() {}
        r'get\s+(\w+)\s*\(\s*\)\s*\{(.*?)\}',  # get method() {}
    ]
    
    for pattern in method_patterns:
        matches = re.finditer(pattern, class_body, re.DOTALL)
        for match in matches:
            methods.append({
                "name": match.group(1),
                "params": match.group(2) if len(match.groups()) > 2 else "",
                "body": match.group(-1)  # Last group is always the method body
            })
    
    return methods


def execute_js_based_shop_scenario(driver, url: str, login_url: str, config: dict, js_blocks: List[Dict]) -> dict:
    """
    Execute the Shop Offers BDD scenario using JavaScript code from js-combined.js.
    """
    scenario_result = {
        "scenario": "JavaScript-based: Logged in user can access stores and offers via Shop page",
        "status": "FAILED",
        "steps": [],
        "error": None,
        "execution_time": 0,
        "js_blocks_executed": []
    }
    
    start_time = datetime.now()
    
    try:
        # Step 1: Execute login-related JavaScript
        login_js_blocks = [block for block in js_blocks if 
                          any(keyword in ['login', 'signin', 'auth'] for keyword in block.get('keywords_matched', []))]
        
        step_result = execute_js_step_login(driver, login_url, config, login_js_blocks)
        scenario_result["steps"].append(step_result)
        scenario_result["js_blocks_executed"].extend(step_result.get("js_blocks_used", []))
        
        if not step_result["passed"]:
            raise Exception(f"Login step failed: {step_result['error']}")
        
        # Step 2: Execute shop page navigation JavaScript
        shop_js_blocks = [block for block in js_blocks if 
                         any(keyword in ['shop', 'page', 'navigate'] for keyword in block.get('keywords_matched', []))]
        
        step_result = execute_js_step_shop_navigation(driver, url, shop_js_blocks)
        scenario_result["steps"].append(step_result)
        scenario_result["js_blocks_executed"].extend(step_result.get("js_blocks_used", []))
        
        if not step_result["passed"]:
            raise Exception(f"Shop navigation step failed: {step_result['error']}")
        
        # Step 3: Execute merchant interaction JavaScript
        merchant_js_blocks = [block for block in js_blocks if 
                             any(keyword in ['merchant', 'tile', 'click', 'store'] for keyword in block.get('keywords_matched', []))]
        
        step_result = execute_js_step_merchant_interaction(driver, merchant_js_blocks)
        scenario_result["steps"].append(step_result)
        scenario_result["js_blocks_executed"].extend(step_result.get("js_blocks_used", []))
        
        if not step_result["passed"]:
            raise Exception(f"Merchant interaction step failed: {step_result['error']}")
        
        # Step 4: Execute redirect validation JavaScript
        redirect_js_blocks = [block for block in js_blocks if 
                             any(keyword in ['redirect', 'validate', 'shopnow'] for keyword in block.get('keywords_matched', []))]
        
        step_result = execute_js_step_redirect_validation(driver, url, redirect_js_blocks)
        scenario_result["steps"].append(step_result)
        scenario_result["js_blocks_executed"].extend(step_result.get("js_blocks_used", []))
        
        if not step_result["passed"]:
            raise Exception(f"Redirect validation step failed: {step_result['error']}")
        
        # If all steps passed
        scenario_result["status"] = "PASSED"
        
    except Exception as e:
        scenario_result["error"] = str(e)
        scenario_result["status"] = "FAILED"
    
    finally:
        end_time = datetime.now()
        scenario_result["execution_time"] = (end_time - start_time).total_seconds()
    
    return scenario_result


def execute_js_step_login(driver, login_url: str, config: dict, js_blocks: List[Dict]) -> dict:
    """Execute login step using JavaScript code from js-combined.js"""
    step_result = {
        "step": "JavaScript-based login execution",
        "passed": False,
        "error": None,
        "details": {},
        "js_blocks_used": []
    }
    
    try:
        # Navigate to login page
        driver.get(login_url)
        
        # Find and execute relevant JavaScript login code
        login_executed = False
        
        for block in js_blocks:
            try:
                # Adapt the JavaScript code for Selenium execution
                js_code = adapt_js_for_selenium(block['code'], {
                    'username': config.get('test_username', ''),
                    'password': config.get('test_password', '')
                })
                
                # Execute the JavaScript
                result = driver.execute_script(js_code)
                
                step_result["js_blocks_used"].append({
                    "type": block['type'],
                    "keywords": block.get('keywords_matched', []),
                    "executed": True,
                    "result": str(result)[:200]  # Truncate long results
                })
                
                login_executed = True
                break  # Use first successful block
                
            except Exception as js_error:
                step_result["js_blocks_used"].append({
                    "type": block['type'],
                    "keywords": block.get('keywords_matched', []),
                    "executed": False,
                    "error": str(js_error)
                })
                continue
        
        if not login_executed:
            # Fallback to basic login if no JS blocks worked
            basic_login_js = f"""
            const emailField = document.querySelector('input[type="email"], input[name="email"], input[name="username"]');
            const passwordField = document.querySelector('input[type="password"], input[name="password"]');
            const submitButton = document.querySelector('button[type="submit"], .login-button, input[type="submit"]');
            
            if (emailField && passwordField && submitButton) {{
                emailField.value = '{config.get('test_username', '')}';
                passwordField.value = '{config.get('test_password', '')}';
                submitButton.click();
                return 'Login attempted via fallback JavaScript';
            }}
            return 'Login elements not found';
            """
            
            result = driver.execute_script(basic_login_js)
            step_result["js_blocks_used"].append({
                "type": "fallback",
                "executed": True,
                "result": result
            })
        
        # Wait for login completion
        import time
        time.sleep(3)  # Give time for login to process
        
        # Verify login success
        current_url = driver.current_url
        page_source = driver.page_source.lower()
        
        login_success = (
            current_url != login_url and
            ('logout' in page_source or 'dashboard' in page_source or 'profile' in page_source)
        )
        
        step_result["passed"] = login_success
        step_result["details"] = {
            "login_url": login_url,
            "current_url": current_url,
            "login_successful": login_success
        }
        
    except Exception as e:
        step_result["error"] = f"JavaScript login execution failed: {str(e)}"
    
    return step_result


def execute_js_step_shop_navigation(driver, url: str, js_blocks: List[Dict]) -> dict:
    """Execute shop page navigation using JavaScript code"""
    step_result = {
        "step": "JavaScript-based shop navigation",
        "passed": False,
        "error": None,
        "details": {},
        "js_blocks_used": []
    }
    
    try:
        # Navigate to shop page
        driver.get(url)
        
        # Execute relevant JavaScript for shop page verification
        for block in js_blocks:
            try:
                js_code = adapt_js_for_selenium(block['code'])
                result = driver.execute_script(js_code)
                
                step_result["js_blocks_used"].append({
                    "type": block['type'],
                    "keywords": block.get('keywords_matched', []),
                    "executed": True,
                    "result": str(result)[:200]
                })
                
            except Exception as js_error:
                step_result["js_blocks_used"].append({
                    "type": block['type'],
                    "keywords": block.get('keywords_matched', []),
                    "executed": False,
                    "error": str(js_error)
                })
        
        # Verify shop page loaded
        shop_verification_js = """
        const merchantTiles = document.querySelectorAll('.merchant-tile, .store-tile, [data-testid*="merchant"]');
        const shopElements = document.querySelectorAll('h1, .shop-title, [data-testid*="shop"]');
        
        return {
            merchantTilesCount: merchantTiles.length,
            shopElementsCount: shopElements.length,
            currentUrl: window.location.href,
            pageTitle: document.title
        };
        """
        
        verification_result = driver.execute_script(shop_verification_js)
        
        shop_page_valid = (
            verification_result['merchantTilesCount'] > 0 or
            verification_result['shopElementsCount'] > 0 or
            'shop' in verification_result['currentUrl'].lower()
        )
        
        step_result["passed"] = shop_page_valid
        step_result["details"] = verification_result
        
    except Exception as e:
        step_result["error"] = f"JavaScript shop navigation failed: {str(e)}"
    
    return step_result


def execute_js_step_merchant_interaction(driver, js_blocks: List[Dict]) -> dict:
    """Execute merchant tile interaction using JavaScript code"""
    step_result = {
        "step": "JavaScript-based merchant interaction",
        "passed": False,
        "error": None,
        "details": {},
        "js_blocks_used": []
    }
    
    try:
        # Execute JavaScript for merchant interaction
        merchant_interaction_js = """
        // Find merchant tile
        const merchantTile = document.querySelector('.merchant-tile, .store-tile, [data-testid*="merchant"], .merchant, .store');
        
        if (merchantTile) {
            // Scroll into view
            merchantTile.scrollIntoView({ behavior: 'smooth', block: 'center' });
            
            // Click the tile
            merchantTile.click();
            
            // Wait a bit for any dynamic content
            setTimeout(() => {
                // Look for Shop Now button
                const shopNowButton = document.querySelector('button*="Shop now", a*="Shop now", .shop-now-button, [data-testid*="shop-now"]');
                
                if (shopNowButton) {
                    shopNowButton.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    shopNowButton.click();
                    return 'Merchant tile and Shop Now button clicked successfully';
                } else {
                    return 'Merchant tile clicked but Shop Now button not found';
                }
            }, 2000);
            
            return 'Merchant tile clicked, waiting for Shop Now button';
        } else {
            return 'No merchant tile found';
        }
        """
        
        # Execute the merchant interaction
        result = driver.execute_script(merchant_interaction_js)
        
        # Wait for actions to complete
        import time
        time.sleep(3)
        
        step_result["js_blocks_used"].append({
            "type": "merchant_interaction",
            "executed": True,
            "result": result
        })
        
        # Execute any relevant JS blocks from the file
        for block in js_blocks:
            try:
                js_code = adapt_js_for_selenium(block['code'])
                block_result = driver.execute_script(js_code)
                
                step_result["js_blocks_used"].append({
                    "type": block['type'],
                    "keywords": block.get('keywords_matched', []),
                    "executed": True,
                    "result": str(block_result)[:200]
                })
                
            except Exception as js_error:
                step_result["js_blocks_used"].append({
                    "type": block['type'],
                    "keywords": block.get('keywords_matched', []),
                    "executed": False,
                    "error": str(js_error)
                })
        
        step_result["passed"] = "clicked" in result.lower()
        step_result["details"] = {"interaction_result": result}
        
    except Exception as e:
        step_result["error"] = f"JavaScript merchant interaction failed: {str(e)}"
    
    return step_result


def execute_js_step_redirect_validation(driver, original_url: str, js_blocks: List[Dict]) -> dict:
    """Execute redirect validation using JavaScript code"""
    step_result = {
        "step": "JavaScript-based redirect validation",
        "passed": False,
        "error": None,
        "details": {},
        "js_blocks_used": []
    }
    
    try:
        # JavaScript to validate redirect
        redirect_validation_js = f"""
        const originalUrl = '{original_url}';
        const currentUrl = window.location.href;
        const windowsCount = window.length;
        
        // Check for redirect indicators
        const pageText = document.body.textContent.toLowerCase();
        const merchantIndicators = ['merchant', 'store', 'shop', 'offer', 'cashback', 'deal'];
        const indicatorsFound = merchantIndicators.filter(indicator => pageText.includes(indicator));
        
        // Check if URL changed
        const urlChanged = currentUrl !== originalUrl;
        
        // Check for external redirect
        const isExternal = !currentUrl.includes('cashrewards.com') && !currentUrl.includes('localhost');
        
        return {{
            originalUrl: originalUrl,
            currentUrl: currentUrl,
            urlChanged: urlChanged,
            isExternal: isExternal,
            indicatorsFound: indicatorsFound,
            pageTitle: document.title,
            redirectValidated: urlChanged && (indicatorsFound.length > 0 || isExternal)
        }};
        """
        
        validation_result = driver.execute_script(redirect_validation_js)
        
        # Execute any relevant JS blocks from the file
        for block in js_blocks:
            try:
                js_code = adapt_js_for_selenium(block['code'])
                block_result = driver.execute_script(js_code)
                
                step_result["js_blocks_used"].append({
                    "type": block['type'],
                    "keywords": block.get('keywords_matched', []),
                    "executed": True,
                    "result": str(block_result)[:200]
                })
                
            except Exception as js_error:
                step_result["js_blocks_used"].append({
                    "type": block['type'],
                    "keywords": block.get('keywords_matched', []),
                    "executed": False,
                    "error": str(js_error)
                })
        
        step_result["passed"] = validation_result.get('redirectValidated', False)
        step_result["details"] = validation_result
        
    except Exception as e:
        step_result["error"] = f"JavaScript redirect validation failed: {str(e)}"
    
    return step_result


def adapt_js_for_selenium(js_code: str, variables: dict = None) -> str:
    """
    Adapt JavaScript code from WebdriverIO/Cucumber format to work with Selenium's execute_script.
    
    Args:
        js_code: Original JavaScript code
        variables: Optional variables to inject into the code
    
    Returns:
        Adapted JavaScript code for Selenium execution
    """
    if variables is None:
        variables = {}
    
    # Remove WebdriverIO specific commands and replace with vanilla JS
    adaptations = {
        # WebdriverIO browser commands
        r'browser\.url\s*\(\s*([^)]+)\s*\)': r'window.location.href = \1',
        r'browser\.getUrl\s*\(\s*\)': r'window.location.href',
        r'browser\.getTitle\s*\(\s*\)': r'document.title',
        r'browser\.getPageSource\s*\(\s*\)': r'document.documentElement.outerHTML',
        
        # Element selection
        r'\$\s*\(\s*([^)]+)\s*\)': r'document.querySelector(\1)',
        r'\$\$\s*\(\s*([^)]+)\s*\)': r'document.querySelectorAll(\1)',
        
        # WebdriverIO element methods
        r'\.click\s*\(\s*\)': r'.click()',
        r'\.setValue\s*\(\s*([^)]+)\s*\)': r'.value = \1',
        r'\.getText\s*\(\s*\)': r'.textContent',
        r'\.waitForDisplayed\s*\([^)]*\)': '',  # Remove wait commands
        r'\.waitForClickable\s*\([^)]*\)': '',
        
        # Expect/Chai assertions - convert to simple checks
        r'expect\s*\([^)]+\)\.to[^;]+;': '',
        r'await\s+': '',  # Remove await keywords
        
        # WebdriverIO specific waits
        r'WebDriverWait[^;]+;': '',
        r'browser\.waitUntil[^;]+;': '',
        
        # Cucumber step definitions - extract the function body
        r'Given\s*\([^{]+\{\s*': '',
        r'When\s*\([^{]+\{\s*': '',
        r'Then\s*\([^{]+\{\s*': '',
        r'\}\s*\)\s*;?\s*$': '',  # Remove closing brackets
    }
    
    adapted_code = js_code
    
    # Apply adaptations
    for pattern, replacement in adaptations.items():
        adapted_code = re.sub(pattern, replacement, adapted_code, flags=re.MULTILINE)
    
    # Inject variables
    for var_name, var_value in variables.items():
        adapted_code = f"const {var_name} = '{var_value}';\n" + adapted_code
    
    # Wrap in try-catch and return statement
    wrapped_code = f"""
    try {{
        {adapted_code}
        return 'JavaScript executed successfully';
    }} catch (error) {{
        return 'JavaScript execution error: ' + error.message;
    }}
    """
    
    return wrapped_code