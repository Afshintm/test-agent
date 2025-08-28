def execute_tests(state: Dict) -> Dict:
    """
    Executes the BDD tests based on the analysis results using Selenium WebDriver.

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
        options.add_argument('--headless')  # Run in headless mode
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--disable-gpu')
        
        driver = webdriver.Chrome(options=options)
        driver.implicitly_wait(10)
        
        # Parse BDD scenario and execute steps
        if "@ShopOffersLoggedin" in query and "Shop" in query:
            test_result = execute_shop_offers_scenario(driver, url, login_url, config)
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
            "execution_summary": f"Executed {len(test_results)} BDD scenario(s). {passed_tests} passed, {failed_tests} failed."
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
                "scenario": "BDD Test Execution",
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


def execute_shop_offers_scenario(driver, url: str, login_url: str, config: dict) -> dict:
    """
    Execute the Shop Offers BDD scenario step by step.
    
    Args:
        driver: Selenium WebDriver instance
        url: Target URL for testing
        login_url: Login page URL
        config: Configuration containing credentials
    
    Returns:
        dict: Test execution result
    """
    scenario_result = {
        "scenario": "Logged in user can access stores and offers via Shop page",
        "status": "FAILED",
        "steps": [],
        "error": None,
        "execution_time": 0
    }
    
    start_time = datetime.now()
    
    try:
        # Step 1: Given I am on the login page
        step_result = execute_step_given_on_login_page(driver, login_url)
        scenario_result["steps"].append(step_result)
        if not step_result["passed"]:
            raise Exception(f"Step failed: {step_result['error']}")
        
        # Step 2: When I log in with a newly created user account
        step_result = execute_step_login_with_user(driver, config)
        scenario_result["steps"].append(step_result)
        if not step_result["passed"]:
            raise Exception(f"Step failed: {step_result['error']}")
        
        # Step 3: Then I should be on the shop page
        step_result = execute_step_verify_shop_page(driver, url)
        scenario_result["steps"].append(step_result)
        if not step_result["passed"]:
            raise Exception(f"Step failed: {step_result['error']}")
        
        # Step 4: When I click on merchant tile button
        step_result = execute_step_click_merchant_tile(driver)
        scenario_result["steps"].append(step_result)
        if not step_result["passed"]:
            raise Exception(f"Step failed: {step_result['error']}")
        
        # Step 5: When I click on Shop now
        step_result = execute_step_click_shop_now(driver)
        scenario_result["steps"].append(step_result)
        if not step_result["passed"]:
            raise Exception(f"Step failed: {step_result['error']}")
        
        # Step 6: Then I validate the merchant page redirect occurred
        step_result = execute_step_validate_redirect(driver, url)
        scenario_result["steps"].append(step_result)
        if not step_result["passed"]:
            raise Exception(f"Step failed: {step_result['error']}")
        
        # If all steps passed
        scenario_result["status"] = "PASSED"
        
    except Exception as e:
        scenario_result["error"] = str(e)
        scenario_result["status"] = "FAILED"
    
    finally:
        end_time = datetime.now()
        scenario_result["execution_time"] = (end_time - start_time).total_seconds()
    
    return scenario_result


def execute_step_given_on_login_page(driver, login_url: str) -> dict:
    """Given I am on the login page"""
    step_result = {
        "step": "Given I am on the login page",
        "passed": False,
        "error": None,
        "details": {}
    }
    
    try:
        driver.get(login_url)
        
        # Wait for page to load and verify we're on login page
        WebDriverWait(driver, 10).until(
            EC.any_of(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='email'], input[name='email']")),
                EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='password'], input[name='password']")),
                EC.title_contains("Login"),
                EC.url_contains("login")
            )
        )
        
        current_url = driver.current_url
        page_title = driver.title
        
        step_result["passed"] = True
        step_result["details"] = {
            "current_url": current_url,
            "page_title": page_title,
            "login_form_present": len(driver.find_elements(By.TAG_NAME, "form")) > 0
        }
        
    except Exception as e:
        step_result["error"] = f"Failed to navigate to login page: {str(e)}"
    
    return step_result


def execute_step_login_with_user(driver, config: dict) -> dict:
    """When I log in with a newly created user account"""
    step_result = {
        "step": "When I log in with a newly created user account",
        "passed": False,
        "error": None,
        "details": {}
    }
    
    try:
        # Find email/username field
        email_selectors = [
            "input[name='email']",
            "input[type='email']",
            "input[name='username']",
            "input[id*='email']",
            "input[id*='username']"
        ]
        
        email_field = None
        for selector in email_selectors:
            try:
                email_field = driver.find_element(By.CSS_SELECTOR, selector)
                break
            except:
                continue
        
        if not email_field:
            raise Exception("Could not find email/username field")
        
        # Find password field
        password_field = driver.find_element(By.CSS_SELECTOR, "input[type='password'], input[name='password']")
        
        # Find submit button
        submit_selectors = [
            "button[type='submit']",
            "input[type='submit']",
            "button:contains('Login')",
            "button:contains('Sign In')",
            ".login-button",
            "#login-button"
        ]
        
        submit_button = None
        for selector in submit_selectors:
            try:
                submit_button = driver.find_element(By.CSS_SELECTOR, selector)
                break
            except:
                continue
        
        if not submit_button:
            # Try finding any button in the form
            submit_button = driver.find_element(By.CSS_SELECTOR, "form button, form input[type='submit']")
        
        # Fill credentials and submit
        email_field.clear()
        email_field.send_keys(config["test_username"])
        
        password_field.clear()
        password_field.send_keys(config["test_password"])
        
        initial_url = driver.current_url
        submit_button.click()
        
        # Wait for login to complete (URL change or specific elements)
        WebDriverWait(driver, 15).until(
            lambda d: d.current_url != initial_url or 
                     len(d.find_elements(By.CSS_SELECTOR, "[data-testid='logout'], .logout, a[href*='logout']")) > 0
        )
        
        # Verify login success
        current_url = driver.current_url
        page_source = driver.page_source.lower()
        
        login_success_indicators = ["logout", "sign out", "dashboard", "profile", "account", "welcome"]
        login_failed_indicators = ["login", "sign in", "error", "invalid", "incorrect"]
        
        success_found = any(indicator in page_source for indicator in login_success_indicators)
        failure_found = any(indicator in page_source for indicator in login_failed_indicators)
        
        if success_found and not failure_found:
            step_result["passed"] = True
            step_result["details"] = {
                "login_successful": True,
                "redirected_url": current_url,
                "success_indicators_found": [ind for ind in login_success_indicators if ind in page_source]
            }
        else:
            raise Exception("Login appears to have failed - no success indicators found or error indicators present")
        
    except Exception as e:
        step_result["error"] = f"Login failed: {str(e)}"
        step_result["details"] = {"current_url": driver.current_url}
    
    return step_result


def execute_step_verify_shop_page(driver, url: str) -> dict:
    """Then I should be on the shop page"""
    step_result = {
        "step": "Then I should be on the shop page",
        "passed": False,
        "error": None,
        "details": {}
    }
    
    try:
        # Navigate to shop page
        driver.get(url)
        
        # Wait for shop page to load
        WebDriverWait(driver, 10).until(
            EC.any_of(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".merchant-tile, .store-tile, [data-testid*='merchant']")),
                EC.presence_of_element_located((By.CSS_SELECTOR, "h1, .shop-title, [data-testid*='shop']")),
                EC.url_contains("Shop")
            )
        )
        
        current_url = driver.current_url
        page_title = driver.title
        
        # Verify shop page elements
        merchant_tiles = driver.find_elements(By.CSS_SELECTOR, ".merchant-tile, .store-tile, [data-testid*='merchant'], .merchant, .store")
        
        step_result["passed"] = True
        step_result["details"] = {
            "current_url": current_url,
            "page_title": page_title,
            "merchant_tiles_count": len(merchant_tiles),
            "on_shop_page": "/Shop" in current_url or "shop" in page_title.lower()
        }
        
    except Exception as e:
        step_result["error"] = f"Failed to verify shop page: {str(e)}"
        step_result["details"] = {"current_url": driver.current_url}
    
    return step_result


def execute_step_click_merchant_tile(driver) -> dict:
    """When I click on merchant tile button"""
    step_result = {
        "step": "When I click on merchant tile button",
        "passed": False,
        "error": None,
        "details": {}
    }
    
    try:
        # Find merchant tiles
        merchant_selectors = [
            ".merchant-tile",
            ".store-tile", 
            "[data-testid*='merchant']",
            ".merchant",
            ".store",
            ".offer-tile",
            "a[href*='merchant']",
            "a[href*='store']"
        ]
        
        merchant_tile = None
        for selector in merchant_selectors:
            try:
                tiles = driver.find_elements(By.CSS_SELECTOR, selector)
                if tiles:
                    merchant_tile = tiles[0]  # Click first available tile
                    break
            except:
                continue
        
        if not merchant_tile:
            raise Exception("Could not find any merchant tile to click")
        
        # Get merchant info before clicking
        merchant_text = merchant_tile.text
        merchant_href = merchant_tile.get_attribute("href") if merchant_tile.tag_name == "a" else None
        
        # Scroll into view and click
        driver.execute_script("arguments[0].scrollIntoView(true);", merchant_tile)
        WebDriverWait(driver, 10).until(EC.element_to_be_clickable(merchant_tile))
        
        initial_url = driver.current_url
        merchant_tile.click()
        
        # Wait for some change (URL change, new elements, etc.)
        WebDriverWait(driver, 10).until(
            lambda d: d.current_url != initial_url or 
                     len(d.find_elements(By.CSS_SELECTOR, ".shop-now, [data-testid*='shop'], button*='Shop'")) > 0
        )
        
        step_result["passed"] = True
        step_result["details"] = {
            "merchant_clicked": merchant_text[:100],  # First 100 chars
            "merchant_href": merchant_href,
            "url_after_click": driver.current_url
        }
        
    except Exception as e:
        step_result["error"] = f"Failed to click merchant tile: {str(e)}"
        step_result["details"] = {"current_url": driver.current_url}
    
    return step_result


def execute_step_click_shop_now(driver) -> dict:
    """When I click on Shop now"""
    step_result = {
        "step": "When I click on Shop now",
        "passed": False,
        "error": None,
        "details": {}
    }
    
    try:
        # Find Shop Now button
        shop_now_selectors = [
            "button*='Shop now'",
            "a*='Shop now'",
            ".shop-now-button",
            "[data-testid*='shop-now']",
            "button:contains('Shop Now')",
            "a:contains('Shop Now')",
            ".shop-now",
            "button[title*='Shop']",
            "a[title*='Shop']"
        ]
        
        shop_now_button = None
        for selector in shop_now_selectors:
            try:
                buttons = driver.find_elements(By.CSS_SELECTOR, selector)
                if buttons:
                    shop_now_button = buttons[0]
                    break
            except:
                continue
        
        # If CSS selectors don't work, try XPath
        if not shop_now_button:
            xpath_selectors = [
                "//button[contains(text(), 'Shop now')]",
                "//a[contains(text(), 'Shop now')]",
                "//button[contains(text(), 'Shop Now')]",
                "//a[contains(text(), 'Shop Now')]",
                "//button[contains(@class, 'shop')]",
                "//a[contains(@class, 'shop')]"
            ]
            
            for xpath in xpath_selectors:
                try:
                    buttons = driver.find_elements(By.XPATH, xpath)
                    if buttons:
                        shop_now_button = buttons[0]
                        break
                except:
                    continue
        
        if not shop_now_button:
            raise Exception("Could not find 'Shop now' button")
        
        # Get initial state
        initial_url = driver.current_url
        initial_window_handles = driver.window_handles
        
        # Scroll into view and click
        driver.execute_script("arguments[0].scrollIntoView(true);", shop_now_button)
        WebDriverWait(driver, 10).until(EC.element_to_be_clickable(shop_now_button))
        shop_now_button.click()
        
        # Wait for redirect or new window
        WebDriverWait(driver, 15).until(
            lambda d: d.current_url != initial_url or len(d.window_handles) > len(initial_window_handles)
        )
        
        current_window_handles = driver.window_handles
        
        step_result["passed"] = True
        step_result["details"] = {
            "button_clicked": True,
            "initial_url": initial_url,
            "new_windows_opened": len(current_window_handles) - len(initial_window_handles),
            "current_url": driver.current_url
        }
        
    except Exception as e:
        step_result["error"] = f"Failed to click Shop now button: {str(e)}"
        step_result["details"] = {"current_url": driver.current_url}
    
    return step_result


def execute_step_validate_redirect(driver, original_shop_url: str) -> dict:
    """Then I validate the merchant page redirect occurred"""
    step_result = {
        "step": "Then I validate the merchant page redirect occurred",
        "passed": False,
        "error": None,
        "details": {}
    }
    
    try:
        # Check if new window/tab was opened
        window_handles = driver.window_handles
        
        if len(window_handles) > 1:
            # Switch to the new window
            driver.switch_to.window(window_handles[-1])
        
        current_url = driver.current_url
        page_title = driver.title
        page_source = driver.page_source.lower()
        
        # Validate that we're not on the original shop page
        redirect_occurred = current_url != original_shop_url
        
        # Look for merchant page indicators
        merchant_indicators = [
            "merchant", "store", "shop", "offer", "cashback", 
            "deal", "coupon", "discount", "brand"
        ]
        
        indicators_found = [indicator for indicator in merchant_indicators if indicator in page_source]
        
        # Additional validation
        external_redirect = not any(domain in current_url for domain in ["cashrewards.com", "localhost"])
        
        if redirect_occurred and (indicators_found or external_redirect):
            step_result["passed"] = True
            step_result["details"] = {
                "redirect_occurred": True,
                "final_url": current_url,
                "page_title": page_title,
                "merchant_indicators_found": indicators_found,
                "external_redirect": external_redirect,
                "windows_count": len(window_handles)
            }
        else:
            raise Exception(f"Redirect validation failed. Still on: {current_url}")
        
    except Exception as e:
        step_result["error"] = f"Failed to validate redirect: {str(e)}"
        step_result["details"] = {
            "current_url": driver.current_url,
            "windows_count": len(driver.window_handles)
        }
    
    return step_result