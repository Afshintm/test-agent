@RegressionTests @ShopOffersFeature
Feature: Shop
  Test Automation for Shop

  @ShopOffersLoggedout @LoggedoutUsers
  Scenario: Logged out user clicks on merchant tile and click shop now, redirected to log in page
    Given I am on the shop page
    When I click on merchant tile button
    When I click on Shop now
    Then I verify cashrewards login page is displayed
