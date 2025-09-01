
        // filepath: steps.js (generated)
        const { Given, When, Then } = require('@wdio/cucumber-framework');
        const chai = require('chai');
        const ShopPage = require('./shop.page');
        const { VariableKeys, SharedVariables } = require('./shared-variables');

        // Robust Given matching your scenario text exactly:
        Given(/^I am on the shop page$/, async () => {
        await ShopPage.open();
        });
        

When(/^I click on merchant tile button$/, async () => {
    await ShopPage.clickOnFeaturedOffers();
});

When(/^I click on Shop now$/, async () => {
    const partialMerchantName = (await browser.getTitle()).split(' ')[0].toLowerCase();
    SharedVariables.set(VariableKeys.MERCHANT, partialMerchantName);

    const mobileOnlyStoreText = await ShopPage.mobileOnlyStoreText;
    const mobileOnlyShop = (mobileOnlyStoreText && await mobileOnlyStoreText.isExisting());
    let currentWindowRect;

    if (mobileOnlyShop) {
        currentWindowRect = await browser.getWindowRect();
        await browser.setWindowRect(10, 10, 300, 600);
    }

    await ShopPage.clickOnShopNow();
    await browser.switchToWindow((await browser.getWindowHandles())[1]);

    if (mobileOnlyShop) {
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
