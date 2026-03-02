// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {IERC20Minimal} from "./IERC20Minimal.sol";

contract ManagedLiquidityPool {
    error InvalidAmount();
    error InvalidToken();
    error InsufficientOutput();
    error InsufficientShares();
    error NotOwner();
    error PoolPaused();
    error TransferFailed();
    error FeeTooHigh();

    event LiquidityAdded(address indexed provider, uint256 amount0, uint256 amount1, uint256 sharesMinted);
    event LiquidityRemoved(address indexed provider, uint256 amount0, uint256 amount1, uint256 sharesBurned);
    event SwapExecuted(address indexed trader, address indexed tokenIn, uint256 amountIn, uint256 amountOut);
    event FeeUpdated(uint16 feeBps);
    event PausedUpdated(bool paused);

    IERC20Minimal public immutable token0;
    IERC20Minimal public immutable token1;

    address public owner;
    uint16 public feeBps;
    bool public paused;

    uint256 public reserve0;
    uint256 public reserve1;
    uint256 public totalShares;

    mapping(address => uint256) public shareBalanceOf;

    constructor(address token0_, address token1_, uint16 feeBps_, address owner_) {
        if (token0_ == address(0) || token1_ == address(0) || token0_ == token1_) revert InvalidToken();
        if (feeBps_ > 1_000) revert FeeTooHigh();
        if (owner_ == address(0)) revert NotOwner();

        token0 = IERC20Minimal(token0_);
        token1 = IERC20Minimal(token1_);
        feeBps = feeBps_;
        owner = owner_;
    }

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    modifier whenNotPaused() {
        if (paused) revert PoolPaused();
        _;
    }

    function addLiquidity(uint256 amount0Desired, uint256 amount1Desired, uint256 minShares)
        external
        whenNotPaused
        returns (uint256 sharesMinted, uint256 actualAmount0, uint256 actualAmount1)
    {
        if (amount0Desired == 0 || amount1Desired == 0) revert InvalidAmount();

        if (totalShares == 0) {
            actualAmount0 = amount0Desired;
            actualAmount1 = amount1Desired;
            sharesMinted = _sqrt(actualAmount0 * actualAmount1);
        } else {
            uint256 sharesFromToken0 = (amount0Desired * totalShares) / reserve0;
            uint256 sharesFromToken1 = (amount1Desired * totalShares) / reserve1;
            sharesMinted = _min(sharesFromToken0, sharesFromToken1);
            actualAmount0 = (sharesMinted * reserve0) / totalShares;
            actualAmount1 = (sharesMinted * reserve1) / totalShares;
        }

        if (sharesMinted == 0 || sharesMinted < minShares) revert InsufficientShares();

        _safeTransferFrom(token0, msg.sender, address(this), actualAmount0);
        _safeTransferFrom(token1, msg.sender, address(this), actualAmount1);

        reserve0 += actualAmount0;
        reserve1 += actualAmount1;
        totalShares += sharesMinted;
        shareBalanceOf[msg.sender] += sharesMinted;

        emit LiquidityAdded(msg.sender, actualAmount0, actualAmount1, sharesMinted);
    }

    function removeLiquidity(uint256 sharesBurned, uint256 minAmount0, uint256 minAmount1)
        external
        returns (uint256 amount0, uint256 amount1)
    {
        if (sharesBurned == 0 || sharesBurned > shareBalanceOf[msg.sender] || sharesBurned > totalShares) {
            revert InsufficientShares();
        }

        amount0 = (sharesBurned * reserve0) / totalShares;
        amount1 = (sharesBurned * reserve1) / totalShares;
        if (amount0 < minAmount0 || amount1 < minAmount1) revert InsufficientOutput();

        shareBalanceOf[msg.sender] -= sharesBurned;
        totalShares -= sharesBurned;
        reserve0 -= amount0;
        reserve1 -= amount1;

        _safeTransfer(token0, msg.sender, amount0);
        _safeTransfer(token1, msg.sender, amount1);

        emit LiquidityRemoved(msg.sender, amount0, amount1, sharesBurned);
    }

    function quoteAddLiquidity(uint256 amount0Desired, uint256 amount1Desired)
        external
        view
        returns (uint256 sharesMinted, uint256 actualAmount0, uint256 actualAmount1)
    {
        if (amount0Desired == 0 || amount1Desired == 0) revert InvalidAmount();
        if (totalShares == 0) {
            sharesMinted = _sqrt(amount0Desired * amount1Desired);
            actualAmount0 = amount0Desired;
            actualAmount1 = amount1Desired;
        } else {
            uint256 sharesFromToken0 = (amount0Desired * totalShares) / reserve0;
            uint256 sharesFromToken1 = (amount1Desired * totalShares) / reserve1;
            sharesMinted = _min(sharesFromToken0, sharesFromToken1);
            actualAmount0 = (sharesMinted * reserve0) / totalShares;
            actualAmount1 = (sharesMinted * reserve1) / totalShares;
        }
    }

    function quoteRemoveLiquidity(uint256 sharesBurned) external view returns (uint256 amount0, uint256 amount1) {
        if (sharesBurned == 0 || sharesBurned > totalShares) revert InsufficientShares();
        amount0 = (sharesBurned * reserve0) / totalShares;
        amount1 = (sharesBurned * reserve1) / totalShares;
    }

    function quoteSwap(address tokenIn, uint256 amountIn)
        public
        view
        returns (uint256 amountOut, uint256 feeAmount, address tokenOut)
    {
        if (amountIn == 0) revert InvalidAmount();

        uint256 reserveIn;
        uint256 reserveOut;
        if (tokenIn == address(token0)) {
            reserveIn = reserve0;
            reserveOut = reserve1;
            tokenOut = address(token1);
        } else if (tokenIn == address(token1)) {
            reserveIn = reserve1;
            reserveOut = reserve0;
            tokenOut = address(token0);
        } else {
            revert InvalidToken();
        }

        feeAmount = amountIn - ((amountIn * (10_000 - feeBps)) / 10_000);
        uint256 amountInAfterFee = amountIn - feeAmount;
        amountOut = (amountInAfterFee * reserveOut) / (reserveIn + amountInAfterFee);
    }

    function swapExactInput(address tokenIn, uint256 amountIn, uint256 minAmountOut)
        external
        whenNotPaused
        returns (uint256 amountOut)
    {
        address tokenOut;
        uint256 feeAmount;
        (amountOut, feeAmount, tokenOut) = quoteSwap(tokenIn, amountIn);
        if (amountOut < minAmountOut || amountOut == 0) revert InsufficientOutput();

        if (tokenIn == address(token0)) {
            _safeTransferFrom(token0, msg.sender, address(this), amountIn);
            reserve0 += amountIn;
            reserve1 -= amountOut;
            _safeTransfer(token1, msg.sender, amountOut);
        } else {
            _safeTransferFrom(token1, msg.sender, address(this), amountIn);
            reserve1 += amountIn;
            reserve0 -= amountOut;
            _safeTransfer(token0, msg.sender, amountOut);
        }

        emit SwapExecuted(msg.sender, tokenIn, amountIn, amountOut);
    }

    function setFeeBps(uint16 newFeeBps) external onlyOwner {
        if (newFeeBps > 1_000) revert FeeTooHigh();
        feeBps = newFeeBps;
        emit FeeUpdated(newFeeBps);
    }

    function setPaused(bool paused_) external onlyOwner {
        paused = paused_;
        emit PausedUpdated(paused_);
    }

    function transferOwnership(address newOwner) external onlyOwner {
        if (newOwner == address(0)) revert NotOwner();
        owner = newOwner;
    }

    function _safeTransfer(IERC20Minimal token, address to, uint256 amount) internal {
        bool success = token.transfer(to, amount);
        if (!success) revert TransferFailed();
    }

    function _safeTransferFrom(IERC20Minimal token, address from, address to, uint256 amount) internal {
        bool success = token.transferFrom(from, to, amount);
        if (!success) revert TransferFailed();
    }

    function _min(uint256 a, uint256 b) internal pure returns (uint256) {
        return a < b ? a : b;
    }

    function _sqrt(uint256 y) internal pure returns (uint256 z) {
        if (y == 0) return 0;
        if (y <= 3) return 1;
        z = y;
        uint256 x = (y / 2) + 1;
        while (x < z) {
            z = x;
            x = ((y / x) + x) / 2;
        }
    }
}
