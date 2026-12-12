import React from "react";
import { Composition } from "remotion";
import { AGLShorts } from "./AGLShorts";
import timeline from "./timeline.json";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="AGLShorts"
      component={AGLShorts}
      durationInFrames={timeline.totalFrames}
      fps={timeline.fps}
      width={timeline.width}
      height={timeline.height}
    />
  );
};
