import Page from "./page.js";

const path = "/member/info";

class SettingsPage extends Page {
  get settingsTitle() {
    return $("h1=Settings");
  }

  get securityLink() {
    return $("span=Security");
  }

  get linkPersonalDetails(){
    return $("span=Personal details");
  }
  get selectGender(){
    return $("#gender");
  }

  get savePersonalDetails(){
    return $("//app-cr-settings-personal//cr-button");
  }

  async open() {
    return super.open(path);
  }

  async openAndWaitTillLoaded() {
    return super.openAndWaitTillLoaded(path);
  }

}

export default new SettingsPage();
