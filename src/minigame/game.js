/**
 * 抖音小游戏唯一入口文件（game.js）
 * 运行环境：抖音小游戏 JS 运行时（无 DOM / 无 CSS）
 */
require('./adapter/tt-adapter.js');
const { bootMiniGame } = require('./core/bootstrap.js');

bootMiniGame();
