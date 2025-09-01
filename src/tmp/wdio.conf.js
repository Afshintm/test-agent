
                exports.config = {
                runner: 'local',
                specs: ['./features/**/*.feature'],
                maxInstances: 1,
                capabilities: [{
                    browserName: 'chrome',
                    'goog:chromeOptions': {
                    args: ['--headless=new', '--no-sandbox', '--disable-dev-shm-usage', '--window-size=1920,1080']
                    }
                }],
                logLevel: 'info',
                framework: 'cucumber',
                cucumberOpts: {
                    require: ['./step-definitions/steps.js'],
                    timeout: 120000
                },
                services: ['chromedriver'],
                reporters: ['spec', ['json', {
                    outputDir: './',
                    outputFileFormat: function(opts) {
                    return `wdio-results-${opts.cid}.json`;
                    }
                }]]
                };
                