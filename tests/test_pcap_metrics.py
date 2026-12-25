from edns_analyzer.pcap_metrics import parse_tshark_tsv


def test_classifies_link_frames():
    sample = "\n".join([
        "72\t17\t\t45772,1053",
        "112\t17\t\t48944,8853",
        "138\t6\t48022,8853\t",
        "213\t6\t48444,8443\t",
        "60\t6\t3001,45678\t",
    ])
    summary = parse_tshark_tsv(sample)
    assert summary["do53"]["captured_frame_bytes"] == 72
    assert summary["doq"]["frames"] == 1
    assert summary["dot"]["frames"] == 1
    assert summary["doh"]["captured_frame_bytes"] == 213
    assert summary["unclassified"]["frames"] == 1
