// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import {ManagedLiquidityPool} from "../src/ManagedLiquidityPool.sol";
import {MockERC20} from "../src/MockERC20.sol";

contract ExternalCaller {
    function addLiquidity(ManagedLiquidityPool pool, uint256 amount0, uint256 amount1, uint256 minShares)
        external
        returns (uint256, uint256, uint256)
    {
        return pool.addLiquidity(amount0, amount1, minShares);
    }

    function setFeeBps(ManagedLiquidityPool pool, uint16 newFeeBps) external {
        pool.setFeeBps(newFeeBps);
    }
}

contract ManagedLiquidityPoolTest {
    MockERC20 internal token0;
    MockERC20 internal token1;
    ManagedLiquidityPool internal pool;
    ExternalCaller internal caller;

    function setUp() public {
        token0 = new MockERC20("Token A", "TKA", 18);
        token1 = new MockERC20("Token B", "TKB", 18);
        pool = new ManagedLiquidityPool(address(token0), address(token1), 30, address(this));
        caller = new ExternalCaller();

        token0.mint(address(this), 1_000_000 ether);
        token1.mint(address(this), 2_000_000 ether);
        token0.mint(address(caller), 1_000_000 ether);
        token1.mint(address(caller), 2_000_000 ether);

        token0.approve(address(pool), type(uint256).max);
        token1.approve(address(pool), type(uint256).max);
    }

    function testInitialLiquidityMinting() public {
        (uint256 sharesMinted, uint256 actualAmount0, uint256 actualAmount1) =
            pool.addLiquidity(100 ether, 200 ether, 0);

        assertEq(sharesMinted, 141421356237309504880, "initial shares");
        assertEq(actualAmount0, 100 ether, "initial amount0");
        assertEq(actualAmount1, 200 ether, "initial amount1");
        assertEq(pool.reserve0(), 100 ether, "reserve0");
        assertEq(pool.reserve1(), 200 ether, "reserve1");
    }

    function testProportionalLiquidityUsesPoolRatio() public {
        pool.addLiquidity(100 ether, 200 ether, 0);
        (uint256 sharesMinted, uint256 actualAmount0, uint256 actualAmount1) = pool.addLiquidity(50 ether, 200 ether, 0);

        assertEq(sharesMinted, 70710678118654752440, "shares minted");
        assertEq(actualAmount0, 50 ether, "actual amount0");
        assertEq(actualAmount1, 100 ether, "actual amount1");
    }

    function testQuoteAndSwapMatch() public {
        pool.addLiquidity(100 ether, 300 ether, 0);
        (uint256 quotedOut,,) = pool.quoteSwap(address(token0), 10 ether);
        uint256 amountOut = pool.swapExactInput(address(token0), 10 ether, quotedOut);

        assertEq(amountOut, quotedOut, "swap output");
        assertEq(token1.balanceOf(address(this)), 2_000_000 ether - 300 ether + amountOut, "token1 balance");
    }

    function testRemoveLiquidityReturnsProportionalAmounts() public {
        (uint256 sharesMinted,,) = pool.addLiquidity(100 ether, 200 ether, 0);
        (uint256 amount0, uint256 amount1) = pool.removeLiquidity(sharesMinted / 2, 0, 0);

        assertEq(amount0, 50 ether, "removed amount0");
        assertEq(amount1, 100 ether, "removed amount1");
        assertEq(pool.reserve0(), 50 ether, "reserve0 after remove");
        assertEq(pool.reserve1(), 100 ether, "reserve1 after remove");
    }

    function testPauseBlocksAddingLiquidity() public {
        pool.setPaused(true);
        (bool success,) = address(pool).call(abi.encodeWithSelector(pool.addLiquidity.selector, 10 ether, 20 ether, 0));
        assertTrue(!success, "paused add liquidity should revert");
    }

    function testOnlyOwnerCanSetFee() public {
        token0.approve(address(pool), type(uint256).max);
        token1.approve(address(pool), type(uint256).max);
        (bool success,) = address(caller).call(abi.encodeWithSelector(caller.setFeeBps.selector, pool, uint16(50)));
        assertTrue(!success, "non-owner fee update should revert");
    }

    function testFeeGuardrailRejectsExcessiveFee() public {
        (bool success,) = address(pool).call(abi.encodeWithSelector(pool.setFeeBps.selector, uint16(1001)));
        assertTrue(!success, "fee above 1000 bps should revert");
    }

    function assertEq(uint256 actual, uint256 expected, string memory message) internal pure {
        require(actual == expected, message);
    }

    function assertTrue(bool condition, string memory message) internal pure {
        require(condition, message);
    }
}
