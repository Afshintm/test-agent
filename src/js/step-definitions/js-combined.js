export default class Page {

  /**
   * Opens a page in async mode. To wait till operation completed use await keyword. 
   * This does not guarantees page was loaded
   *
   */
  async open(path) {

    await browser.maximizeWindow();
  
    // Check if there are cookies to set
    const cookiesArray = SharedVariables.get(SharedVariables.COOKIES);
    if (cookiesArray && cookiesArray.length > 0) {
      // Set cookies and clean up
      try {
        await browser.url(path);
        await browser.setCookies(cookiesArray);
        SharedVariables.set(SharedVariables.COOKIES, undefined);
      } 
      catch (error) {
        Reporter.logStr('Exception while setting cookies', JSON.stringify(error));
      }
    }
  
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
  async saveBrowserLogs() {
    const browserLogs = await browser.getLogs('browser');
    Reporter.logAttachment('Browser Logs as JSON', browserLogs, 'application/json');
  }

   /**
   * This function saves the current browser cookies
   *
   */
   async saveBrowserCookies() {
    const browserCookies = await browser.getAllCookies();
    Reporter.logAttachment('Browser Cookies as JSON', browserCookies, 'application/json');
  }

}
// finished page.js


class ShopPage extends Page {


  get SignOut() {
    return $("//a[contains(text(),'Sign out')]");
  }

  get featuredOffers() {
    // WORKAROUND - exclude offers that contain "eonx" to avoid eGift Cards
    return $('h4=Offers you won\'t want to miss').parentElement().parentElement().$('a[href^="/store"]:not([href^="/store/eonx"]):not([href^="/store/a-ec"])');
  }

  get BoostedCashback() {
    // WORKAROUND - exclude offers that contain "eonx" to avoid eGift Cards
    return $('//h4[text()="Boosted cashback"]/parent::*/following-sibling::*//a[not(.//img[contains(@src, "eonx") or contains(@src,"a-ec")])]');
  }

  async getPopularStores(tileName) {
    if (tileName) {
      return $(`//h4[text()="Popular stores"]/parent::*/following-sibling::*//a[not(.//img[contains(@src, "eonx")])]//span[text()="${tileName}"]`);
    } else {
      return $('//h4[text()="Popular stores"]/parent::*/following-sibling::*//a[not(.//img[contains(@src, "eonx") or contains(@src,"a-ec")])]');
    }
  }

  get InStore() {
    return $('//h4[text()="In-store"]/parent::*/following-sibling::*//a[not(.//img[contains(@src, "eonx") or contains(@src,"a-ec")])]');
  }
  get TrendingStores() {
    return $('//h4[text()="Trending stores"]/parent::*/following-sibling::*//a[not(.//img[contains(@src, "eonx") or contains(@src,"a-ec")])]');
  }

  get modal() {
    return $('.modal');
  }

  get closeModalBtn() {
    return $('.modal__cross-web svg');
  }

  async faveIcon(carousel) {
    if (carousel == "popular-stores-carousel") {
      return $(`//div[@data-test-id="${carousel}"]//div[@data-test-id="store-card-content"]//button`);
    } else if (carousel == "featured-offers-carousel" || carousel == "boosted-offers-carousel") {
      return $(`//div[@data-test-id="${carousel}"]//a[not(contains(@href, "adzerk"))]//div[@data-test-id="offer-card-content"]//button`);
    } else {
      return $(`//div[@data-test-id="${carousel}"]//div[@data-test-id="offer-card-content"]//button`);
    }
  }

  async getFaveIconAttribute(carousel, attribute) {
    return (await this.faveIcon(carousel)).getAttribute(attribute);
  }

  async handleOccasionalModal() {
    if (await this.modal.isDisplayed()) {
      await this.closeModalBtn.click();
    }
  }
  /**
 * Prepares an element for clicking by ensuring it exists, scrolling it into view,
 * waiting for it to be clickable, and then performing a click action.
 *
 * @param {Element} element - The element to be prepared and clicked.
 */
  async prepareForClickingAndClick(element) {
    await element.waitForExist({ timeout: 5000 });
    await element.scrollIntoView({ block: "center", inline: "center" });
    await element.waitForClickable({ timeout: 5000 });
    await element.click();
  }

  async clickOnFavouriteIcon(carousel) {
    await this.prepareForClickingAndClick(await this.faveIcon(carousel));
  }

  /**
   * @description: This function clicks on first merchant tile of featured offers carousel on the shop page
   */
  async clickOnFeaturedOffers() {
    await this.prepareForClickingAndClick(this.featuredOffers);
  }

  /**
   * @description: This function clicks on first merchant tile of boosted cashback carousel on the shop page
   */
  async ClickBoostedCashback() {
    await this.prepareForClickingAndClick(this.BoostedCashback);
  }

  /**
   * @description: This function clicks on first merchant tile of popular stores carousel on the shop page
   */
  async ClickPopularStores(tileName) {
    const element = await this.getPopularStores(tileName);
    await element.waitForClickable();
    await element.click();
  }

  /**
   * @description: This function clicks on first merchant tile of in-store carousel on the shop page
   */
  async ClickInStore() {
    await this.prepareForClickingAndClick(this.InStore);
  }

  /**
   * @description: This function clicks on first merchant tile of trending stores carousel on the shop page
   */
  async ClickTrendingStores() {
    await this.prepareForClickingAndClick(this.TrendingStores);
  }

  get btnShopNow() {
    return $('#btn-shop-now');
  }

  //this should be in the header page
  get clickHistory() {
    return $('a=Click history');
  }

  get mobileOnlyStoreText() {
    return $('[data-test-id="store-unavailable-info"]');
  }

  get buyNow() {
    return $('[data-cy="add-to-cart"]');
  }

  get sidePanelChevron() {
    return $('[data-icon="/icons/base/chevron.svg"]');
  }

  get eWalletFrame() {
    return $("#eonx-ewallet-frame iframe");
  }

  get enterAmountInputText() {
    return $('[data-cy="input"]');
  }

  get paymentOption() {
    return $("#app .flex.grow.text-center h2");
  }

  get selectOrAddPaymentMethod() {
    return $("#app .flex.h-12.shrink span");
  }

  get selectPaymentMethod() {
    return $$("#app .flex.relative.flex")[0]; //Use the first credit/debit card to purchase a gift card
  }

  get selectPaymentMethodHeader() {
    return $("#app .flex.grow.flex-col h2");
  }

  get paymentSummaryHeader() {
    return $("#app .flex.grow.flex-col h2");
  }

  get doPay() {
    return $$("#app .base-button__label")[1];
  }
  get enterCVVLabel() {
    return $("#app .popup-layout.flex-1 h2");
  }
  get enterCVV() {
    return $('#app [data-cy="input"]');
  }

  get confirmCVV() {
    return $("#app .fixed button .base-button__label");
  }

  get getConfirmationHeader() {
    return $("#app .flex.grow h2");
  }

  get confirmationDone() {
    return $('//*[contains(text(), "Done")]');
  }

  get eWalletCloseButton() {
    return $('[data-icon="/icons/base/close.svg"]');
  }

  get heroBanner() {
    return $('div[data-test-id="hero-banner"]');
  }

  get secondaryBanner() {
    return $('div[data-test-id="secondary-banner"]');
  }

  get giftCardSection() {
    return $('div[data-test-id="giftcard-stores-carousel"]');
  }

  get getInspiredSection() {
    return $('[data-test-id="featured-articles-carousel"]');
  }

  get circularLoader() {
    return $('svg.circular-loader');
  }

  /**
   * @description: This function clicks on the shop now button of selected merchant page
   *
   */
  async clickOnShopNow() {
    await this.btnShopNow.scrollIntoView({ block: "center", inline: "nearest" });
    await this.btnShopNow.click();
  }

  async verifyUrl() {
    return super.verifyUrl(URL);
  }

  async open() {
    return super.open(URL);
  }

  async openAndWaitTillLoaded() {
    return super.openAndWaitTillLoaded(URL);
  }

  
  get listOfHeroBanner(){
    return $$("//*[@class='splide__list']/li//img[contains(@alt,'banner')]")
  }

  get featuredOfferImageList(){
    return $$("//*[@data-test-id='featured-offers-carousel']//img[@data-test-id='offer-card-image']")
  }
  get secondaryBannerImageList(){
    return $$("//*[@data-test-id='secondary-banner']//*[@class='splide__list']//img[contains(@alt,'banner')]")
  }

  get stickBanner(){
    return $("//standalone-stickybanner");
  }

  async compareAdsImageUrl(image) {
    const regex = /^https:\/\/circuit\.uat\.aws\.cashrewards\.com\.au\/Advertisers\/.*/;
    return regex.test(image);
  }

  async compareStickBannerAdsImage(image){
    const regex = /^https:\/\/circuit\.uat\.aws\.cashrewards\.com\.au\/circuitImpression\.gif\?.*/;
    return regex.test(image);
  }

}

//export default new ShopPage();

// finished shop.page.js


/**
 *
 *
 * @class Header
 * @extends {Page}
 */
class Header extends Page {
    /**
     *
     *
     * @readonly
     * @memberof Header
     */
    get linkProfileIcon() {

        return $('#user');
    }

    get userBalance() {
        return $('#user>span');
    }

    get hamburgerMenu() {
        return $('#hamburger');
    }

    get lnkReferFriend() {
        return $('//a[contains(.,"Refer and get")]');
    }

    get settings() {
        return $('//a[contains(text(),"Settings")]');
    }

    get userModal() {
        return $('//user-profile/div');
    }

    get settingsBtn() {
        return $('[href="/member"]');
    }

    get myRewardsBtn() {
        return $('[href="/member-rewards/my-rewards"]');
    }

    get myClickHistory() {
        return $('a=Click history');
    }

    get standardIcon() {
        return $('[alt="cashreward-logo"]');
    }

    get help() {

        return $('[href="https://help.cashrewards.com.au/support/home"]');
    }

    get searchTextBox() {
        return $('//cr-global-header/div/div/div/search-bar/form/div/input');
    }

    get searchTextBoxSmall() {
        return $('//cr-global-header/div/div/search-bar/form/div/input');
    }

    get searchButton() {
        return $('//cr-global-header/div/div/div/search-bar/form/div/*[local-name() = "svg"]');
    }

    get triggerForChromeExtPopup() {
        return $('div.fixed.top-0');
    }

    get chromeExtMaybeLaterButton() {
        return $('button=Maybe later');
    }

    get favouriteIcon() {
        return $("#gheader a[href='/for-you']");
    }

    get signInButton() {
        return $("a=Sign In");
    }

    get joinNowButton() {
        return $("a=Join now");
    }

    // CPS-9415 13/11/2023 adding notification centre bell object
    get notificationCentreButton() {
        return $("#open-notification-centre");
    }

    get myGiftCardsLink() {
        return $("button*=My gift cards");
    }
    
    get topSearchRecentMerchant() {
        return $("//p[contains(text(), 'RECENT STORES')]/following-sibling::div[1]");
    }

    get categoriesDropdownButton() {
        return $('//nav-header//span[contains(text(), "Categories")]');
    }

    get categoryQuickLinks() {
        return $$('nav-highlight a');
    }

    get categoryMenuLinks() {
        return $$('nav-category a');
    }

    async categoryQuickLink(categoryName) {
        return $(`//nav-highlight//a[contains(text(), "${categoryName}")]`);
    }

    async categoryLinkInDropdown(categoryName) {
        return $(`//nav-category//a[text() = "${categoryName}"]`);
    }

    async logout() {
        return super.open('/account/logout');
    }

    async openSettings() {
        return super.open('/member/info');
    }

    async verifySettings() {
        return super.verifyUrl('/member/info');
    }

    /**
     *@description: This function deals with the popup after signup
     *
     */

    async signUpPopup() {
        const isDisplayed = await (await $('[alt=close-icon]')).isDisplayed();
        if (isDisplayed) {
            await (await $('[alt=close-icon]')).click();
        }
    }

    /**
     *@description: This function enters the merchant name in the search text box and click in shop page
     *
     */
    async searchMerchant(merchantName) {

        await this.searchTextBox.waitForDisplayed();
        for (const c of merchantName) {
            await this.searchTextBox.addValue(c);
            await browser.pause(500);
          }

        await this.searchButton.click();
    }

    /**
    *@description: This function enters the first three letters of merchant in the search text box and click in shop page
    *
    */

    async searchMerchantWithLetters(merchantLetters) {

        for (const c of merchantLetters) {
            await this.searchTextBox.addValue(c);
            await browser.pause(500);
          }
    }

    async userMenuLinks(text) {
        return $('user-menu').$(`=${text}`);
    }
}

//export default new Header();

//finished header.page.js

class Footer {
  get categoryLinks() {
    return $$('//footer-links//a[text() = "Categories"]//parent::*//a');
  }

  async categoryLink(categoryName) {
    return $(`//footer-links//a[text() = "Categories"]//parent::*//a[text() = "${categoryName}"]`);
  }

  get footerStickyBanner() {
    return $('//standalone-stickybanner');
  }

  get footerMarqueeBanner() {
    return $('//marquee-banner');
  }

  get footerSocialLinks() {
    return $('footer-socials');
  }

  async footerLinks(flinkText,column){
    return $(`//footer-links//nav[${column}]/a[text() = "${flinkText}"]`);
  }

}

//export default new Footer();

//finished footer.page.js


const carouselTitle = {
    "Featured Offers": "featured-offers-carousel",
    "Personalised Offers": "personalised-stores-carousel",
    "Boosted Offers": "boosted-offers-carousel",
    "Gift Cards Offers": "giftcard-stores-carousel",
    "Popular Stores": "popular-stores-carousel",
    "Trending Stores": "trending-stores-carousel",
}

When(/^I click on merchant tile button$/, async () => {
    await ShopPage.clickOnFeaturedOffers();
});

When(/^I click on Shop now$/, async () => {
    // In order to check if we click through to the correct merchant
    // we try to guess the merchant domain name from the merchant name
    const partialMerchantName = (await browser.getTitle()).split(' ')[0].toLowerCase();
    SharedVariables.set(VariableKeys.MERCHANT, partialMerchantName);

    const mobileOnlyStoreText = await ShopPage.mobileOnlyStoreText;
    const mobileOnlyShop = (mobileOnlyStoreText && await mobileOnlyStoreText.isExisting());
    let currentWindowRect;

    if (mobileOnlyShop) {
        currentWindowRect = await browser.getWindowRect();
        // imitate mobile to make button appear and be clickable
        await browser.setWindowRect(10, 10, 300, 600);
    }

    await ShopPage.clickOnShopNow();
    // WORKAROND - Can't reliable switch to tab with url containing '/go' so:
    await browser.switchToWindow((await browser.getWindowHandles())[1]); // open second tab

    if (mobileOnlyShop) {
        // restore window size
        if (currentWindowRect) {
            await browser.setWindowRect(
                currentWindowRect.x, currentWindowRect.y,
                currentWindowRect.width, currentWindowRect.height
            );
        }
        await browser.maximizeWindow();
    }
});

Then(/^I verify cashrewards (.*) page is displayed$/, async (loginUrl) => {
    await browser.pause(5000);
    await browser.switchWindow('/login');
    let currentUrl = await browser.getUrl();
    chai.expect(currentUrl).to.contain(loginUrl);
});


Then(/^I validate the merchant page is displayed$/, async () => {
    const partialMerchantName = SharedVariables.get(VariableKeys.MERCHANT);
    await ShopPage.circularLoader.waitForDisplayed({ timeout: 18000 });
    const startTime = Date.now();
    while (await ShopPage.circularLoader.isDisplayed() && Date.now() - startTime < 120000) {
        await browser.pause(500);
    }
    await browser.waitUntil(async () => {
        const url = await browser.getUrl();
        return url.includes(partialMerchantName);
    }, { timeoutMsg: `URL: ${await browser.getUrl()} never matched ${partialMerchantName}` });
    const currentUrl = await browser.getUrl();
    chai.expect(currentUrl).to.contain(partialMerchantName);
    await browser.closeWindow();
    await browser.switchWindow('cashrewards');
});

Then(/^I validate the merchant page redirect occurred$/, async () => {
    const redirectUrl = '/go/';
    let url = await browser.getUrl();
    await ShopPage.circularLoader.waitForDisplayed({ timeout: 18000 });
    await browser.waitUntil(async () => {
        url = await browser.getUrl();
        return url.includes(redirectUrl);
    }, { timeoutMsg: `URL: ${await browser.getUrl()} never matched ${redirectUrl}` });
    chai.expect(url).to.contain(redirectUrl);
    await browser.closeWindow();
    await browser.switchWindow('cashrewards');
});

When(/^I click on boosted cashback tile button$/, async () => {
    await ShopPage.ClickBoostedCashback();
});

// Leave 'tileName' empty to pick the first tile under popular stores
When('I click on popular stores tile button {string}', async (tileName) => {
    await ShopPage.ClickPopularStores(tileName);
});

When(/^I click on In store tile button$/, async () => {
    await ShopPage.ClickInStore();
});

When(/^I click on Trending stores tile button$/, async () => {
    await ShopPage.ClickTrendingStores();
});

When(`I click on {string} favourite icon`, async (carousel) => {
    await ShopPage.clickOnFavouriteIcon(carouselTitle[carousel]);
});

Then(`the {string} favourites icon should be coloured`, async (carousel) => {
    let label;
    const expectedLabel = "Click to unfavourite the store";
    await browser.waitUntil(async () => {
        label = await ShopPage.getFaveIconAttribute(carouselTitle[carousel], "aria-label");
        return label.toString() === expectedLabel;
    }, { timeout: 2000, timeoutMsg: "Favourite icon not checked after 2000ms" });
    chai.expect(label.toString()).to.equal(expectedLabel);
});

Then(`the {string} favourites icon should be uncoloured`, async (carousel) => {
    let label;
    const expectedLabel = "Click to favourite the store";
    await browser.waitUntil(async () => {
        label = await ShopPage.getFaveIconAttribute(carouselTitle[carousel], "aria-label");
        return label.toString() === expectedLabel;
    }, { timeout: 2000, timeoutMsg: "Favourite icon not unchecked after 2000ms" });
    chai.expect(label.toString()).to.equal("Click to favourite the store")
});

Then('I see the hero banner', async () => {
    chai.expect(await ShopPage.heroBanner.isDisplayed()).to.be.true;
});

Given('I visit the shop page using a {word}', async (deviceType) => {
    await ShopPage.open();
    switch (deviceType) {
        case "Desktop":
            await browser.setWindowSize(1920, 1080);
            break;
        case "Tablet":
            await browser.setWindowSize(768, 1024);
            break;
        case "Mobile":
            await browser.setWindowSize(320, 767);
            break;
    }
});

Then('I verify hero banner ads on shop page', async () => {
    let heroBannerList = await ShopPage.listOfHeroBanner;
    if (heroBannerList.length >= 1) {
        chai.expect(await ShopPage.compareAdsImageUrl(await heroBannerList[0].getAttribute('src')), 'No ad found at 1st position for hero banner').to.be.true;
    }
    if (heroBannerList.length >= 2) {
        chai.expect(await ShopPage.compareAdsImageUrl(await heroBannerList[1].getAttribute('src')), 'No ad found at 2nd position for hero banner').to.be.true;
    }
});

Then('I verify featured offers ads on shop page', async () => {
    let featuredOfferList = await ShopPage.featuredOfferImageList;
    if (featuredOfferList.length >= 2) {
        chai.expect(await ShopPage.compareAdsImageUrl(await featuredOfferList[1].getAttribute('src')), ).to.be.true;
    }
    if (featuredOfferList.length >= 6) {
        chai.expect(await ShopPage.compareAdsImageUrl(await featuredOfferList[5].getAttribute('src'))).to.be.true;
    }
    if (featuredOfferList.length >= 9) {
        chai.expect(await ShopPage.compareAdsImageUrl(await featuredOfferList[8].getAttribute('src'))).to.be.true;
    }
});

Then('I verify secondary banner ads on shop page', async () => {
    let secondaryBannerList = await ShopPage.secondaryBannerImageList;
    if (secondaryBannerList.length > 0) {
        for (let i = 0; i < secondaryBannerList.length; i++) {
            chai.expect(await ShopPage.compareAdsImageUrl(await secondaryBannerList[i].getAttribute('src')), `No ad found at ${i+1} position for secondary banner`).to.be.true;
        }
    }
});

Then('I verify sticky banner ads on shop page', async () => {
    let stickyBanner = await ShopPage.stickBanner;
    chai.expect(await ShopPage.compareStickBannerAdsImage(await stickyBanner.shadow$("img").getAttribute('src')),'No ad found for sticky banner').to.be.true;
});

Then('I should see the header menu appear', async () => {
    SharedVariables.set(VariableKeys.BULKERRORS, []);
    const device = await SharedVariables.get(VariableKeys.DEVICE);
    const categoryElement = await Header.categoryQuickLink("All Stores");

    const verifyElementDisplayed = async (element, errorMessage) => {
        await bulkTryCatchIsDisplayed(element, errorMessage);
    };

    await verifyElementDisplayed(Header.linkProfileIcon, "Profile icon is missing");
    await verifyElementDisplayed(Header.notificationCentreButton, "Notification icon is missing");
    await verifyElementDisplayed(Header.favouriteIcon, "Favoutires button is missing");
    await verifyElementDisplayed(categoryElement, "Categories All Stores category is missing");
    await verifyElementDisplayed(Header.categoriesDropdownButton, "Categories button is missing");
    if (device !== "Laptop") {
        await verifyElementDisplayed(Header.hamburgerMenu, "Hamburger menu is missing");
    };

    const searchInput = device === "Laptop" || device === "Desktop"
        ? Header.searchTextBox
        : Header.searchTextBoxSmall;
    await verifyElementDisplayed(searchInput, "Search input box is missing");

    const errors = await SharedVariables.get(VariableKeys.BULKERRORS);
    if (errors?.length) {
        throw new Error(JSON.stringify(await errors, null, 2));
    }
});

Then('I should see the body content appear', async () => {
    SharedVariables.set(VariableKeys.BULKERRORS, []);

    const storesYouMightLove = await ShopPage.faveIcon("personalised-stores-carousel");
    const offersYouWontWantToMiss = await ShopPage.faveIcon("featured-offers-carousel");
    const boostedCashback = await ShopPage.faveIcon("boosted-offers-carousel")
    const popularStores = await ShopPage.faveIcon("popular-stores-carousel");
    //const getInspired = await ShopPage.faveIcon("featured-articles-carousel");

    const verifyElementDisplayed = async (element, errorMessage) => {
        await bulkTryCatchIsDisplayed(element, errorMessage);
    };

    await verifyElementDisplayed(storesYouMightLove, "Shop Page 'Popular Stores' section is missing");
    await verifyElementDisplayed(offersYouWontWantToMiss, "Shop Page 'Offer you won't want to miss' section is missing");
    await verifyElementDisplayed(boostedCashback, "Shop Page 'Boosted Cashback' section is missing");
    await verifyElementDisplayed(ShopPage.giftCardSection, "Shop Page 'Gift Cards' section is missing");
    await verifyElementDisplayed(ShopPage.heroBanner, "Shop Page 'Hero Banner' is missing");
    await verifyElementDisplayed(ShopPage.secondaryBanner, "Shop Page 'Secondary Banner' is missing");
    await verifyElementDisplayed(ShopPage.TrendingStores, "Shop Page 'Trending Stores' section is missing");
    await verifyElementDisplayed(popularStores, "Shop Page 'Popular Stores' section is missing");
    //await verifyElementDisplayed(getInspired ,"Shop Page 'Get Inspired' section is missing");

    const errors = await SharedVariables.get(VariableKeys.BULKERRORS);
    if (errors?.length) {
        throw new Error(JSON.stringify(await errors, null, 2));
    }
});

Then('I should see the footer section appear', async () => {
    let device = SharedVariables.get(VariableKeys.DEVICE);
    const privacyPolicy = await Footer.footerLinks("Privacy policy", 1);

    await bulkTryCatchIsDisplayed(privacyPolicy, "Footer 'Privacy policy' link is missing");
    await bulkTryCatchIsDisplayed(Footer.footerStickyBanner, "Footer 'sticky banner' is missing");
    await bulkTryCatchIsDisplayed(Footer.footerMarqueeBanner, "Footer 'marquee banner' is missing");
    await bulkTryCatchIsDisplayed(Footer.footerSocialLinks, "Footer Social links (Twitter,Facebook,etc) are  missing");

    const helpCentreIndex = (device === "Laptop" || device === "Desktop") ? 1 : 2;
    const helpCentre = await Footer.footerLinks("Help centre", helpCentreIndex);
    await bulkTryCatchIsDisplayed(helpCentre, "Footer 'Help centre' link is missing");

    const errors = await SharedVariables.get(VariableKeys.BULKERRORS)
    if (errors?.length) {
        throw new Error(JSON.stringify(await errors, null, 2));
    }
});

Then('I should see the user profile balance in the header', async () => {
    // Then I should see the user profile balance in the header

    await Header.userBalance.waitForExist({ timeout: 10000 });
    await Header.userBalance.scrollIntoView();
    await Header.userBalance.waitForDisplayed();
    let balance = 0;

    try {
        const rawBalance = (await Header.userBalance.getText());
        balance = Math.floor(rawBalance.replace(/[^0-9.]/g, '') || 0);
    } catch (error) {
        console.error("User Balance not present in header", error.message);
    }

    chai.expect(balance).to.be.at.least(0).and.below(100000);
});
