"""
JMX File Generator.

Generates valid Apache JMeter .jmx test plan XML with:
- User Defined Variables (static)
- JSON Extractors (correlation)
- HTTP Samplers with Header Managers
- Response Assertions
- Duration Assertions
"""

import xml.etree.ElementTree as ET
from urllib.parse import urlparse


def _indent(elem, level=0):
    """Add pretty-print indentation to XML elements."""
    indent_str = "\n" + "  " * level
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = indent_str + "  "
        if not elem.tail or not elem.tail.strip():
            elem.tail = indent_str
        for child in elem:
            _indent(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = indent_str
    else:
        if level and (not elem.tail or not elem.tail.strip()):
            elem.tail = indent_str


def _prop(parent, name, value=""):
    """Create a stringProp element."""
    prop = ET.SubElement(parent, "stringProp")
    prop.set("name", name)
    prop.text = str(value)
    return prop


def _bool_prop(parent, name, value=False):
    """Create a boolProp element."""
    prop = ET.SubElement(parent, "boolProp")
    prop.set("name", name)
    prop.text = "true" if value else "false"
    return prop


def _int_prop(parent, name, value=0):
    """Create an intProp element."""
    prop = ET.SubElement(parent, "intProp")
    prop.set("name", name)
    prop.text = str(value)
    return prop


def generate_jmx(
    requests: list,
    variables: dict,
    correlations: list,
    assertions: list,
) -> str:
    """
    Generate a complete JMeter JMX test plan.

    Args:
        requests: Processed request list (with variable replacements applied)
        variables: Static UDV dict {name: value}
        correlations: Correlation mappings list
        assertions: Assertion configs per request

    Returns:
        JMX XML string
    """
    # Build assertion lookup by request index
    assertion_map = {}
    for a in assertions:
        assertion_map[a["request_index"]] = a.get("assertions", [])

    # Build correlation lookup: source_index -> list of extractors
    extractor_map = {}
    for corr in correlations:
        src_idx = corr["source_index"]
        if src_idx not in extractor_map:
            extractor_map[src_idx] = []
        extractor_map[src_idx].append(corr)

    # Root
    root = ET.Element("jmeterTestPlan")
    root.set("version", "1.2")
    root.set("properties", "5.0")
    root.set("jmeter", "5.6.3")

    hash_tree_root = ET.SubElement(root, "hashTree")

    # Test Plan
    test_plan = ET.SubElement(hash_tree_root, "TestPlan")
    test_plan.set("guiclass", "TestPlanGui")
    test_plan.set("testclass", "TestPlan")
    test_plan.set("testname", "HAR Converted Test Plan")
    test_plan.set("enabled", "true")
    _prop(test_plan, "TestPlan.comments", "Auto-generated from HAR with correlation and assertions")
    _bool_prop(test_plan, "TestPlan.functional_mode", False)
    _bool_prop(test_plan, "TestPlan.tearDown_on_shutdown", True)
    _bool_prop(test_plan, "TestPlan.serialize_threadgroups", False)

    # Inline UDV placeholder in TestPlan element
    ep = ET.SubElement(test_plan, "elementProp")
    ep.set("name", "TestPlan.user_defined_variables")
    ep.set("elementType", "Arguments")
    ep.set("guiclass", "ArgumentsPanel")
    ep.set("testclass", "Arguments")
    ep.set("testname", "User Defined Variables")
    ep.set("enabled", "true")
    cp = ET.SubElement(ep, "collectionProp")
    cp.set("name", "Arguments.arguments")
    _prop(test_plan, "TestPlan.user_define_classpath", "")

    # Test Plan hash tree
    tp_ht = ET.SubElement(hash_tree_root, "hashTree")

    # --- User Defined Variables (static) ---
    if variables:
        udv = ET.SubElement(tp_ht, "Arguments")
        udv.set("guiclass", "ArgumentsPanel")
        udv.set("testclass", "Arguments")
        udv.set("testname", "User Defined Variables")
        udv.set("enabled", "true")

        coll = ET.SubElement(udv, "collectionProp")
        coll.set("name", "Arguments.arguments")

        for var_name, var_value in variables.items():
            arg = ET.SubElement(coll, "elementProp")
            arg.set("name", var_name)
            arg.set("elementType", "Argument")
            _prop(arg, "Argument.name", var_name)
            _prop(arg, "Argument.value", var_value)
            _prop(arg, "Argument.metadata", "=")

        ET.SubElement(tp_ht, "hashTree")

    # --- Thread Group ---
    tg = ET.SubElement(tp_ht, "ThreadGroup")
    tg.set("guiclass", "ThreadGroupGui")
    tg.set("testclass", "ThreadGroup")
    tg.set("testname", "Thread Group")
    tg.set("enabled", "true")
    _prop(tg, "ThreadGroup.on_sample_error", "continue")

    lc = ET.SubElement(tg, "elementProp")
    lc.set("name", "ThreadGroup.main_controller")
    lc.set("elementType", "LoopController")
    lc.set("guiclass", "LoopControlPanel")
    lc.set("testclass", "LoopController")
    lc.set("testname", "Loop Controller")
    lc.set("enabled", "true")
    _bool_prop(lc, "LoopController.continue_forever", False)
    _prop(lc, "LoopController.loops", "1")

    _prop(tg, "ThreadGroup.num_threads", "1")
    _prop(tg, "ThreadGroup.ramp_time", "1")
    _prop(tg, "ThreadGroup.duration", "")
    _prop(tg, "ThreadGroup.delay", "")
    _bool_prop(tg, "ThreadGroup.same_user_on_next_iteration", True)

    tg_ht = ET.SubElement(tp_ht, "hashTree")

    # --- Group by domain for Transaction Controllers ---
    domain_groups = {}
    for idx, req in enumerate(requests):
        domain = req.get("domain", "")
        if domain not in domain_groups:
            domain_groups[domain] = []
        domain_groups[domain].append((idx, req))

    use_transactions = len(domain_groups) > 1

    for domain, indexed_requests in domain_groups.items():
        if use_transactions:
            tc = ET.SubElement(tg_ht, "TransactionController")
            tc.set("guiclass", "TransactionControllerGui")
            tc.set("testclass", "TransactionController")
            tc.set("testname", f"Requests to {domain}")
            tc.set("enabled", "true")
            _bool_prop(tc, "TransactionController.includeTimers", False)
            _bool_prop(tc, "TransactionController.parent", True)
            tc_ht = ET.SubElement(tg_ht, "hashTree")
            parent_ht = tc_ht
        else:
            parent_ht = tg_ht

        for idx, req in indexed_requests:
            req_assertions = assertion_map.get(idx, [])
            req_extractors = extractor_map.get(idx, [])
            _add_http_sampler(parent_ht, req, req_assertions, req_extractors)

    _indent(root)
    xml_str = ET.tostring(root, encoding="unicode", xml_declaration=False)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str


def _add_http_sampler(parent_ht, req: dict, assertions: list, extractors: list):
    """Add an HTTP Request Sampler with Header Manager, Assertions, and Extractors."""
    method = req.get("method", "GET")
    path = req.get("path", "/")
    sampler_name = f"{method} {path}"

    sampler = ET.SubElement(parent_ht, "HTTPSamplerProxy")
    sampler.set("guiclass", "HttpTestSampleGui")
    sampler.set("testclass", "HTTPSamplerProxy")
    sampler.set("testname", sampler_name)
    sampler.set("enabled", "true")

    # Request body / params
    body = req.get("body", "")
    query_params = req.get("query_params", [])

    if body:
        _bool_prop(sampler, "HTTPSampler.postBodyRaw", True)
        args_elem = ET.SubElement(sampler, "elementProp")
        args_elem.set("name", "HTTPsampler.Arguments")
        args_elem.set("elementType", "Arguments")
        coll = ET.SubElement(args_elem, "collectionProp")
        coll.set("name", "Arguments.arguments")
        arg = ET.SubElement(coll, "elementProp")
        arg.set("name", "")
        arg.set("elementType", "HTTPArgument")
        _bool_prop(arg, "HTTPArgument.always_encode", False)
        _prop(arg, "Argument.value", body)
        _prop(arg, "Argument.metadata", "=")
    elif query_params:
        args_elem = ET.SubElement(sampler, "elementProp")
        args_elem.set("name", "HTTPsampler.Arguments")
        args_elem.set("elementType", "Arguments")
        args_elem.set("guiclass", "HTTPArgumentsPanel")
        args_elem.set("testclass", "Arguments")
        args_elem.set("testname", "User Defined Variables")
        args_elem.set("enabled", "true")
        coll = ET.SubElement(args_elem, "collectionProp")
        coll.set("name", "Arguments.arguments")
        for param in query_params:
            arg = ET.SubElement(coll, "elementProp")
            arg.set("name", param["name"])
            arg.set("elementType", "HTTPArgument")
            _bool_prop(arg, "HTTPArgument.always_encode", True)
            _bool_prop(arg, "HTTPArgument.use_equals", True)
            _prop(arg, "Argument.name", param["name"])
            _prop(arg, "Argument.value", param["value"])
            _prop(arg, "Argument.metadata", "=")
    else:
        args_elem = ET.SubElement(sampler, "elementProp")
        args_elem.set("name", "HTTPsampler.Arguments")
        args_elem.set("elementType", "Arguments")
        args_elem.set("guiclass", "HTTPArgumentsPanel")
        args_elem.set("testclass", "Arguments")
        args_elem.set("testname", "User Defined Variables")
        args_elem.set("enabled", "true")
        coll = ET.SubElement(args_elem, "collectionProp")
        coll.set("name", "Arguments.arguments")

    _prop(sampler, "HTTPSampler.domain", req.get("domain", ""))
    _prop(sampler, "HTTPSampler.port", req.get("port", ""))
    _prop(sampler, "HTTPSampler.protocol", req.get("protocol", ""))
    _prop(sampler, "HTTPSampler.path", path)
    _prop(sampler, "HTTPSampler.method", method)
    _prop(sampler, "HTTPSampler.contentEncoding", "UTF-8")
    _bool_prop(sampler, "HTTPSampler.follow_redirects", True)
    _bool_prop(sampler, "HTTPSampler.auto_redirects", False)
    _bool_prop(sampler, "HTTPSampler.use_keepalive", True)
    _bool_prop(sampler, "HTTPSampler.DO_MULTIPART_POST", False)

    # Sampler hash tree
    sampler_ht = ET.SubElement(parent_ht, "hashTree")

    # Header Manager
    headers = req.get("headers", [])
    if headers:
        hm = ET.SubElement(sampler_ht, "HeaderManager")
        hm.set("guiclass", "HeaderPanel")
        hm.set("testclass", "HeaderManager")
        hm.set("testname", "HTTP Header Manager")
        hm.set("enabled", "true")
        coll = ET.SubElement(hm, "collectionProp")
        coll.set("name", "HeaderManager.headers")
        for h in headers:
            hdr = ET.SubElement(coll, "elementProp")
            hdr.set("name", h["name"])
            hdr.set("elementType", "Header")
            _prop(hdr, "Header.name", h["name"])
            _prop(hdr, "Header.value", h["value"])
        ET.SubElement(sampler_ht, "hashTree")

    # JSON Extractors (correlation)
    for ext in extractors:
        _add_json_extractor(sampler_ht, ext)

    # Assertions
    for assertion in assertions:
        if not assertion.get("enabled", True):
            continue
        atype = assertion.get("type", "")
        if atype == "response_code":
            _add_response_code_assertion(sampler_ht, assertion)
        elif atype == "json_path":
            _add_json_path_assertion(sampler_ht, assertion)
        elif atype == "duration":
            _add_duration_assertion(sampler_ht, assertion)


def _add_json_extractor(sampler_ht, corr: dict):
    """Add a JSON Path Extractor (Post Processor) for correlation."""
    extractor = ET.SubElement(sampler_ht, "JSONPostProcessor")
    extractor.set("guiclass", "JSONPostProcessorGui")
    extractor.set("testclass", "JSONPostProcessor")
    extractor.set("testname", f"Extract {corr['variable_name']}")
    extractor.set("enabled", "true")

    # Convert dot-notation to JSONPath
    json_path = corr.get("json_path", "")
    # Handle array notation
    jpath = "$." + json_path if not json_path.startswith("$") else json_path

    _prop(extractor, "JSONPostProcessor.referenceNames", corr["variable_name"])
    _prop(extractor, "JSONPostProcessor.jsonPathExprs", jpath)
    _prop(extractor, "JSONPostProcessor.match_numbers", "1")
    _prop(extractor, "JSONPostProcessor.defaultValues", "NOT_FOUND")

    ET.SubElement(sampler_ht, "hashTree")


def _add_response_code_assertion(sampler_ht, assertion: dict):
    """Add a Response Assertion for HTTP status code."""
    ra = ET.SubElement(sampler_ht, "ResponseAssertion")
    ra.set("guiclass", "AssertionGui")
    ra.set("testclass", "ResponseAssertion")
    ra.set("testname", f"Assert Response Code = {assertion['value']}")
    ra.set("enabled", "true")

    coll = ET.SubElement(ra, "collectionProp")
    coll.set("name", "Asserion.test_strings")
    sp = ET.SubElement(coll, "stringProp")
    sp.set("name", "49586")
    sp.text = assertion["value"]

    _prop(ra, "Assertion.custom_message", "")
    _prop(ra, "Assertion.test_field", "Assertion.response_code")
    _bool_prop(ra, "Assertion.assume_success", False)
    _int_prop(ra, "Assertion.test_type", 8)  # Equals

    ET.SubElement(sampler_ht, "hashTree")


def _add_json_path_assertion(sampler_ht, assertion: dict):
    """Add a JSON Path Assertion."""
    ja = ET.SubElement(sampler_ht, "JSONPathAssertion")
    ja.set("guiclass", "JSONPathAssertionGui")
    ja.set("testclass", "JSONPathAssertion")
    ja.set("testname", f"Assert {assertion['path']} = {assertion['expected']}")
    ja.set("enabled", "true")

    _prop(ja, "JSON_PATH", assertion["path"])
    _prop(ja, "EXPECTED_VALUE", assertion["expected"])
    _bool_prop(ja, "JSONVALIDATION", True)
    _bool_prop(ja, "EXPECT_NULL", False)
    _bool_prop(ja, "INVERT", False)
    _bool_prop(ja, "ISREGEX", False)

    ET.SubElement(sampler_ht, "hashTree")


def _add_duration_assertion(sampler_ht, assertion: dict):
    """Add a Duration Assertion."""
    da = ET.SubElement(sampler_ht, "DurationAssertion")
    da.set("guiclass", "DurationAssertionGui")
    da.set("testclass", "DurationAssertion")
    da.set("testname", f"Assert Duration <= {assertion['threshold_ms']}ms")
    da.set("enabled", "true")

    _prop(da, "DurationAssertion.duration", str(assertion["threshold_ms"]))

    ET.SubElement(sampler_ht, "hashTree")
