
            // filepath: shop.page.js (generated)
            class ShopPage {
            get featuredOffers() 
            { 
                return $("h4=Offers you won't want to miss"); 
                    }
            get btnShopNow() { return $('#btn-shop-now'); }
            get mobileOnlyStoreText() { 
                // Optional element: if not present, isExisting() will be false
                return $('#mobile-only-store-text');
            }

            async open() {
                const target = process.env.TEST_URL || '/';
                await browser.url(target);
                await browser.maximizeWindow();
            }

            async clickOnFeaturedOffers() {
                const el = this.featuredOffers;
                await el.scrollIntoView({ block: 'center', inline: 'nearest' });
                await el.click();
            }

            async clickOnShopNow() {
                const el = this.btnShopNow;
                await el.scrollIntoView({ block: 'center', inline: 'nearest' });
                await el.click();
            }
            }

            module.exports = new ShopPage();
            