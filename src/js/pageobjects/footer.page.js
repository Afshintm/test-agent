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

export default new Footer();
