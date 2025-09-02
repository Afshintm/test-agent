import { SharedVariables, VariableKeys } from '../tools/shared-variables.js';


export const bulkTryCatchIsDisplayed = async (element, errorMessage) => {
    try { 
        await element.waitForExist({ timeout: 10000 });
        await element.scrollIntoView();
        const visible = await element.waitForDisplayed({timeout:5000});
        chai.expect(visible).to.be.true;
    } catch (error) {
        SharedVariables.push(VariableKeys.BULKERRORS, `{"${errorMessage}": "${error.message}"}`);
    }

}