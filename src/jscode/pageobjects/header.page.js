import Page from './page.js';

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

export default new Header();
