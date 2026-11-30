import asyncio


async def inspect():
    from langchain_mcp_adapters.client import MultiServerMCPClient

    KEY = "mind_D7SYbsZYhZhhQ46pDjEqwEXtpQRZjOpWokCCcO-SWTjGsnNPz2M_rXUX8p0K7Bms"
    client = MultiServerMCPClient(
        {
            "mind": {
                "transport": "streamable_http",
                "url": "https://m-i-n-d.ai/mcp",
                "headers": {"Authorization": "Bearer " + KEY},
            }
        }
    )
    tools = await client.get_tools()
    tool_map = {t.name: t for t in tools}

    # Peek inside Call Summaries folder (70 docs)
    print("=== Call Summaries folder (sample) ===")
    result = await tool_map["mind_query"].ainvoke(
        {"query": "customer call summary banking", "mode": "naive", "limit": 5}
    )
    raw = result[0]["text"] if isinstance(result, list) else str(result)
    out = raw.encode("ascii", "replace").decode("ascii")
    print(out[:2000])

    # Peek inside Customer Profiles folder (29 docs)
    print("")
    print("=== Customer Profiles sample ===")
    result2 = await tool_map["mind_query"].ainvoke(
        {"query": "customer profile banking contact", "mode": "local", "limit": 3}
    )
    raw2 = result2[0]["text"] if isinstance(result2, list) else str(result2)
    out2 = raw2.encode("ascii", "replace").decode("ascii")
    print(out2[:1500])


asyncio.run(inspect())
