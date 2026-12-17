// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// A witness for the CredReview register. The first custodian attests the
/// frozen option set. A different address confirms a particular ordered record.
/// All identifiers are opaque off-chain commitments, never application files.
contract ReviewGate {
    address public immutable custodian;
    address public immutable supervisor;
    struct Record {
        bytes32 opening;
        uint256 revision;
        bytes32 choice;
        bytes32 digest;
        uint256 confirmedAt;
    }
    mapping(bytes32 => Record) public current;
    mapping(bytes32 => mapping(bytes32 => bool)) public allowed;
    event Locked(bytes32 indexed key, bytes32 opening);
    event Proposed(bytes32 indexed key, uint256 revision, bytes32 choice, bytes32 digest);
    event Confirmed(bytes32 indexed key, uint256 revision, bytes32 digest);

    constructor(address first, address second) {
        require(first != address(0) && second != address(0) && first != second, "distinct custodians");
        custodian = first;
        supervisor = second;
    }

    function lockCase(bytes32 key, bytes32 opening, bytes32[] calldata options) external {
        require(msg.sender == custodian && current[key].opening == 0, "locked or unauthorized");
        require(opening != 0 && options.length >= 4 && options.length <= 202, "invalid opening");
        current[key].opening = sha256(abi.encodePacked(opening, options));
        for (uint i; i < options.length; ++i) {
            require(options[i] != 0 && !allowed[key][options[i]], "invalid option");
            allowed[key][options[i]] = true;
        }
        emit Locked(key, opening);
    }

    function propose(bytes32 key, uint256 revision, bytes32 choice, bytes32 digest) external {
        Record storage r = current[key];
        require(msg.sender == custodian && allowed[key][choice], "unauthorized or ineligible");
        require(revision > r.revision && digest != 0, "stale revision");
        r.revision = revision;
        r.choice = choice;
        r.digest = digest;
        r.confirmedAt = 0;
        emit Proposed(key, revision, choice, digest);
    }

    function confirm(bytes32 key, uint256 revision, bytes32 digest) external {
        Record storage r = current[key];
        require(msg.sender == supervisor && r.confirmedAt == 0, "unauthorized or confirmed");
        require(revision != 0 && r.revision == revision && r.digest == digest, "wrong record");
        r.confirmedAt = block.number;
        emit Confirmed(key, revision, digest);
    }
}
