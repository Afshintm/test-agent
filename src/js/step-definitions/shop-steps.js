import { Given, Then, When } from '@wdio/cucumber-framework';
import ShopPage from '../pageobjects/shop.page.js';
import Header from '../pageobjects/header.page.js';
import Footer from '../pageobjects/footer.page.js'
import { SharedVariables, VariableKeys } from '../tools/shared-variables.js';
import { bulkTryCatchIsDisplayed } from '../tools/bulk-try-catch-isdisplayed.js';
import screenshoter from '../tools/screenshoter.js';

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
