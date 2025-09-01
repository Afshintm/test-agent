
            exports.config = {
            runner: 'local',
            specs: ['./wdio_work/features/**/*.feature'],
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
                require: ['./wdio_work/step-definitions/steps.js'],
                timeout: 120000
            },
            services: ['chromedriver'],
            reporters: ['spec', ['json', {
                outputDir: './wdio_work/',
                outputFileFormat: function(opts) {
                return `wdio-results-${opts.cid}.json`;
                }
            }]]
            };
            