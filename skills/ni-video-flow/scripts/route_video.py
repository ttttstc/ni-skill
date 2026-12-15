"""Plan one shot without connecting to providers or spending credits."""
import argparse
import json

MODES = ("painting", "i2v", "t2v", "city3d", "fpv", "turntable", "longform",
         "remake", "v2v", "upscale", "audio-post", "hyperframes")


def plan(mode, requested="auto", *, exact=False, draft=False, flow_source=False):
    if flow_source and mode != "upscale":
        raise ValueError("--flow-source 只适用于原片超分")
    if mode == "remake":
        result = {"backend": "rea-video", "operation": "decompose", "previs": False}
        if requested != "auto" or exact or draft:
            result["shot_constraints"] = {"backend": requested, "exact": exact, "draft": draft}
        return result
    spatial = mode in {"city3d", "fpv", "turntable"}
    if mode in {"audio-post", "hyperframes"}:
        if requested != "auto" or exact or draft:
            raise ValueError("纯后期不调用视频生成后端，请把生成镜头拆开规划")
        return {"backend": "post", "operation": mode, "previs": False}
    if mode == "v2v":
        if exact or requested not in {"auto", "h3"}:
            raise ValueError("视频重绘仅支持实验性 H3，无法保证逐帧轨迹")
        backend, operation = "h3", "v2v-probe"
    elif mode == "upscale":
        if exact or requested == "h3" or (requested == "flow" and not flow_source):
            raise ValueError("外部视频用 Colab 超分，Flow 原片才可选 Flow 原生超分")
        backend = ("flow" if flow_source else "colab") if requested == "auto" else requested
        operation = "upscale"
    elif requested == "colab" and not spatial and not exact:
        raise ValueError("直接渲染需要场景和相机。仅需 Colab 算力时请选 H3")
    elif exact or requested == "colab" or (spatial and requested == "auto" and not draft):
        if requested in {"flow", "h3"}:
            raise ValueError("精确轨迹要求逐帧渲染，请确认是否接受生成漂移")
        backend, operation = "colab", "blender-render"
    else:
        backend = ("flow" if draft else "h3") if requested == "auto" else requested
        operation = "first-last" if spatial else mode
    return {"backend": backend, "operation": operation,
            "previs": spatial and backend != "colab"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--backend", choices=["auto", "colab", "h3", "flow"], default="auto")
    parser.add_argument("--exact", action="store_true")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--flow-source", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(plan(args.mode, args.backend, exact=args.exact,
                              draft=args.draft, flow_source=args.flow_source)))
    except ValueError as exc:
        parser.error(str(exc))
