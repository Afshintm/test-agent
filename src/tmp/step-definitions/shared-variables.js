
            // filepath: shared-variables.js (generated)
            class VariableKeys {
            static MERCHANT = "merchant";
            static DEVICE = "device";
            static BULKERRORS = "bulk_errors";
            static COOKIES = "cookies";
            }
            class SharedVariables {
            static _vars = new Map();
            static set(key, val) { this._vars.set(key, val); }
            static get(key) { return this._vars.get(key); }
            }
            module.exports = { VariableKeys, SharedVariables };
            