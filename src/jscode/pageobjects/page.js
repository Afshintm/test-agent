import { expect } from 'chai';
import { SharedVariables } from '../tools/shared-variables.js';

global.chai = {
  expect: expect
};

export default class Page {

  /**
   * Opens a page in async mode. To wait till operation completed use await keyword. 
   * This does not guarantees page was loaded
   *
   */
  async open(path) {

    await browser.maximizeWindow();
  
    // // Check if there are cookies to set
    //const cookiesArray = SharedVariables.get(SharedVariables.COOKIES);
    // if (cookiesArray && cookiesArray.length > 0) {
    //   // Set cookies and clean up
    //   try {
    //     await browser.url(path);
    //     await browser.setCookies(cookiesArray);
    //     SharedVariables.set(SharedVariables.COOKIES, undefined);
    //   } 
    //   catch (error) {
    //     //Reporter.logStr('Exception while setting cookies', JSON.stringify(error));
    //     console.error('Exception while setting cookies', JSON.stringify(error));
    //   }
    // }
  
    // Always navigate to the specified URL
    return browser.url(path);
  }

  /**
   * Opens the page and returns a promise to wait till page is fully loaded
   *
   */
  async openAndWaitTillLoaded(path) {
    await this.open(path);

    return this.waitForPageLoad(120000);
  }

  /**
   * Opens the page in new Tab and returns a promise to wait till page is fully loaded
   *
   */
  async openInNewTabAndWaitTillLoaded(path) {
    await browser.newWindow(path);

    return this.waitForPageLoad(120000);
  }

/**
 * Waits for the page to load completely. Do not call this functn immediately clicking the button that will navigate to a different page
 *  This code will immediately start checking for if page is already loaded and may check current page (old) instead of a new one
 *
 * @param {number} [timeout=30000] - The maximum time to wait for the page to load in milliseconds.
 *
 * @returns {Promise<void>} A promise that resolves when the page has loaded or rejects on timeout.
 */
  async waitForPageLoad(timeout = 30000) {

    await browser.waitUntil(async () => {
      return (await browser.execute(() => document.readyState === "complete"));
    }, {
      timeout: timeout,
      timeoutMsg: `Page did not load successfully after ${timeout / 1000} seconds with Url ${await browser.getUrl()}`,
    });
  }

/**
 * Waits for the browser's URL to match the expected URL using specified options
 *
 * @param {string} expectedUrl - The URL to wait for (exact match by default, case-insensitive)
 *   This URL will be normalized to lowercase and have the base URL prepended if it doesn't already start with it
 * @param {object} [urlMatchOptions] - Optional options for URL matching
 * @param {number} [urlMatchOptions.timeout=30000] - The timeout duration in milliseconds
 * @param {boolean} [urlMatchOptions.partialMatch] - If true, it checks if the current URL contains the expected URL
 *
 * @returns {Promise<void>} A promise that resolves when the browser's URL matches the expected URL or rejects on timeout
 *   If the URL doesn't match after the specified timeout, an assertion failure will be triggered with the actual and expected URLs
 *
 * @throws {Error} If any unexpected errors occur during the URL comparison, they will be propagated
 *
 * @example
 * // Usage with default options:
 * await waitForUrlAndExpectToMatch('/shop');
 * await waitForUrlAndExpectToMatch('https://www.uat.aws.cashrewards.com.au/shop');
 *
 * // Usage with custom options and a case-insensitive comparator:
 * await waitForUrlAndExpectToMatch('/shop', {
 *     timeout: 10000,
 *     partialMatch: true,
 * });
 */
  async waitForUrlAndExpectToMatch( expectedUrl, urlMatchOptions = {/*timeout, partialMatch*/} ) {

    // backfill missing values for the veryfyUrlOptions parameter by destructuring an input object
    const {
      timeout = 60000, 
      partialMatch = false
    } = urlMatchOptions;

    // normalise expectedUrl to be lower-cased and have baseUrl in the beginning 
    expectedUrl = expectedUrl.toLowerCase();
    const baseUrl = browser.options.baseUrl;
    if(!expectedUrl.startsWith( baseUrl.toLowerCase() )) {
      expectedUrl = baseUrl.toLowerCase() + expectedUrl;
    }

    //
    // Cannot use timeoutMsg to output current URL because it is evaluated
    //  at a time browser.waitUntil is being called, not when tmeoutOccurs
    //  by the time timeout happens, URL could be changed to something else already
    //  and reporting would show incorrect (misleading) Url
    // Try / catch / expect flow, catches timeout error and correctly initialises error reporting
    //
    try {
      await browser.waitUntil(async () => {
          const currentUrl = await browser.getUrl();

          const res = partialMatch ? 
            (currentUrl.toLowerCase().includes(expectedUrl)) :      // partial case-insensitive match
            currentUrl.toLowerCase() === expectedUrl;               // exact case-insensitive match

          return res;
        },
        {
          timeout: timeout,
          timeoutMsg: 'WaitUntilTimeoutError' //`Current URL did not match ${expectedUrl} after ${timeout / 1000} seconds`
        });
    }
    catch (error) {
      if (error.message === 'WaitUntilTimeoutError') {
        //waitUntil has exited by timeout
        const currentUrl = await browser.getUrl();

        //proper reporting of Url mismatch
        chai.expect(currentUrl).to.equal(expectedUrl, `Current URL ${currentUrl} did not match ${expectedUrl} after ${timeout / 1000} seconds`);
      }
      else {
        throw error;  //propagate other errors
      }
    }
  }

/**
 * Validates the current URL to match the expected URL using specified options. By default will do partial case-insensitive match
 *
 * @param {string} expectedUrl - The URL to match against
 * @param {object} [urlMatchOptions] - Optional options for URL matching
 * @param {boolean} [urlMatchOptions.partialMatch=true] - If true, check if the current URL contains the expected URL
 * @param {boolean} [urlMatchOptions.timeout] - timeout to wait for Url to become a match. Default value is the same as for waitForUrlAndExpectToMatch
 *
 * @throws {Error} If the current URL does not match the expected URL after a timeout
 */
 async verifyUrl(expectedUrl, urlMatchOptions = {partialMatch: true} ) {

    // will assert if not matched within the timeout
    await this.waitForUrlAndExpectToMatch(expectedUrl, urlMatchOptions);
 }

 /**
  * Saves the current browser's console logs as a JSON attachment to reporter (to Allure)
  *
  */
  // async saveBrowserLogs() {
  //   const browserLogs = await browser.getLogs('browser');
  //   Reporter.logAttachment('Browser Logs as JSON', browserLogs, 'application/json');
  // }

   /**
   * This function saves the current browser cookies
   *
   */
  //  async saveBrowserCookies() {
  //   const browserCookies = await browser.getAllCookies();
  //   Reporter.logAttachment('Browser Cookies as JSON', browserCookies, 'application/json');
  // }

}
