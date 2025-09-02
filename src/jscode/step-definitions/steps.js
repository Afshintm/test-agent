import { Given, Then, When } from '@wdio/cucumber-framework';
import ShopPage from '../pageobjects/shop.page.js';
//import shopPage from '../pageobjects/shop.page.js';

const { VariableKeys, SharedVariables } = require('../tools/shared-variables.js');

SharedVariables.initialize();

const carouselTitle = {
    "Featured Offers": "featured-offers-carousel",
    "Personalised Offers": "personalised-stores-carousel",
    "Boosted Offers": "boosted-offers-carousel",
    "Gift Cards Offers": "giftcard-stores-carousel",
    "Popular Stores": "popular-stores-carousel",
    "Trending Stores": "trending-stores-carousel",
}

Given(/^I am on the shop page$/, async () => {
        await ShopPage.openAndWaitTillLoaded();
        });

When(/^I click on merchant tile button$/, async () => {
    await ShopPage.clickOnFeaturedOffers();
});

When(/^I click on Shop now$/, async () => {

    ShopPage.waitForPageLoad(10000);
    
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
