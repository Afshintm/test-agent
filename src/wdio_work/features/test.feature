@RegressionTests @ShopOffersFeature
Feature: Shop
  Test Automation for Shop

  @ShopOffersLoggedin
  Scenario: Logged in user can access stores and offers via Shop page
    Given I am on the shop page
    When I click on merchant tile button
    When I click on Shop now
    Then I verify cashrewards login page is displayed
