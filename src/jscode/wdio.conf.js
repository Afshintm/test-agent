
            exports.config = {
            runner: 'local',
            specs: ['./jscode/features/**/*.feature'],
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
                require: ['./jscode/step-definitions/steps.js'],
                timeout: 120000
            },
            services: ['chromedriver'],
            reporters: ['spec', ['json', {
                outputDir: './jscode/',
                outputFileFormat: function(opts) {
                return `wdio-results-${opts.cid}.json`;
                }
            }]],
            /**
             * Gets executed before test execution begins. At this point you can access to all global
             * variables like `browser`. It is the perfect place to define custom commands.
             * @param {Array.<Object>} capabilities list of capabilities details
             * @param {Array.<String>} specs        List of spec file paths that are to be run
             * @param {Object}         browser      instance of created browser/device session
             */
            before: async function (/*capabilities, specs*/) {
                browser.setTimeout({ pageLoad: 60000 });
                // Extract tags from the command line arguments
                const tagsIndex = process.argv.indexOf("--cucumberOpts.tags");

                if (tagsIndex !== -1 && tagsIndex < process.argv.length - 1) {
                const customTags = process.argv[tagsIndex + 1];

                // Pass the customTags to your test context if needed
                browser.customTags = customTags;
                }
            },
        };
            