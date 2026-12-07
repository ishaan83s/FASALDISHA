import type {
  DistrictLandscapeVariant,
  SkyPalette,
  WeatherAtmosphere,
} from '../../themes/regionalThemes';

export interface RegionalSceneProps {
  palette: SkyPalette;
  variant: DistrictLandscapeVariant;
  atmosphere: WeatherAtmosphere;
  styles: Record<string, string>;
}
