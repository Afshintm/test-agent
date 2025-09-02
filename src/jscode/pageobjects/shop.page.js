import Page from './page.js';
const URL = 'https://www.cashrewards.com.au/shop';

class ShopPage extends Page {


  get SignOut() {
    return $("//a[contains(text(),'Sign out')]");
  }

  get featuredOffers() {
    // WORKAROUND - exclude offers that contain "eonx" to avoid eGift Cards
    return $('//h4[starts-with(text(),"Offers you won")]').parentElement().parentElement().$('a[href^="/store"]:not([href^="/store/eonx"]):not([href^="/store/a-ec"])');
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
    await element.waitForExist({ timeout: 15000 });
    await element.scrollIntoView({ block: "center", inline: "center" });
    await element.waitForClickable({ timeout: 15000 });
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
    //return $('#btn-shop-now');
    return $('//a[contains(text(),"Shop now")]')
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
    await this.prepareForClickingAndClick(this.btnShopNow);
    // await this.btnShopNow.scrollIntoView({ block: "center", inline: "nearest" });
    // await this.btnShopNow.click();
  }

  async verifyUrl() {
    return super.verifyUrl(URL);
  }

  async open() {
    return super.open(URL);
  }

  async openAndWaitTillLoaded() {
    console.log(`Navigating to URL: ${URL}`);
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

export default new ShopPage();
