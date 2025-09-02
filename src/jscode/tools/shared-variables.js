/**
 * Common repository for sharing variables between Cucumber steps.
 *
 * @class
 */
class SharedVariables {
  static initialize() {
    SharedVariables.variables = {};
  }

  static set(key, value) {
    SharedVariables.variables[key] = value;
  }

  static get(key) {
    return SharedVariables.variables[key];
  }

  static push(key, value) {
    if (!SharedVariables.variables[key]) {
      SharedVariables.variables[key] = [];
    }
    SharedVariables.variables[key].push(value);
  }
}

const VariableKeys = {
  EMAIL: 'username',
  EMAIL_PROMO: 'username_promo',
  PASSWORD: 'password',
  TOKEN: 'token',
  TOKEN_PROMO: 'token_promo',
  BANK_ACCOUNT: 'bank_account',
  MERCHANT: 'merchant',
  MEMBER_ID: 'member_id',
  CASHBACK_AMOUNT: 'cashback_amount',
  DEVICE: 'Default',
  BULKERRORS: [],
  // expects array of cookie objects {name, value}
  COOKIES: 'cookies',
  QA_ACCOUNT_PASSWORDS: 'qa_account_passwords',
};

module.exports = {
  SharedVariables,
  VariableKeys
};
